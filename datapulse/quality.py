"""Compute data profiles and validation findings in Spark."""

from dataclasses import dataclass
from functools import reduce
from operator import and_
from typing import Literal

from pyspark.sql import Column, DataFrame, Window
from pyspark.sql import functions as F

RuleType = Literal["required", "duplicate_row", "duplicate_key", "email", "date", "decimal"]


@dataclass(frozen=True)
class Rule:
    kind: RuleType
    columns: tuple[int, ...] = ()


@dataclass(frozen=True)
class Finding:
    rule_id: str
    rule: Rule
    eligible_rows: int
    failed_rows: int
    groups: int | None


@dataclass(frozen=True)
class ColumnProfile:
    name: str
    inferred_type: str
    missing: int
    distinct: int


@dataclass(frozen=True)
class Validation:
    records: DataFrame
    rows: int
    affected_rows: int
    findings: tuple[Finding, ...]


def missing(value: Column) -> Column:
    return value.isNull() | value.rlike(r"(?U)^\s*$")


def _text(value: Column) -> Column:
    return F.regexp_replace(value, r"(?U)^\s+|\s+$", "")


def _format(kind: str, value: Column) -> Column:
    text = _text(value)
    if kind == "email":
        return text.rlike(r"^[^@\s]+@[^@\s.]+(?:\.[^@\s.]+)+$")
    if kind == "date":
        return text.rlike(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}$") & F.try_to_timestamp(
            text, F.lit("yyyy-MM-dd")
        ).isNotNull()
    if kind == "decimal":
        return text.rlike(r"^[+-]?(?:[0-9]+(?:\.[0-9]+)?|\.[0-9]+)$")
    if kind == "integer":
        return text.rlike(r"^[+-]?[0-9]+$")
    if kind == "boolean":
        return F.lower(text).isin("true", "false")
    raise ValueError(f"Unknown format rule {kind!r}")


def profile(frame: DataFrame, headers: tuple[str, ...]) -> tuple[int, tuple[ColumnProfile, ...]]:
    candidate_types = ("boolean", "integer", "decimal", "date", "email")
    metrics = [F.count("*").alias("rows")]
    for field in frame.columns:
        value = F.col(field)
        absent = missing(value)
        metrics.extend(
            [
                F.count_if(absent).alias(f"{field}_missing"),
                F.count_distinct(F.when(~absent, value)).alias(f"{field}_distinct"),
            ]
        )
        metrics.extend(
            F.count_if(~absent & ~_format(kind, value)).alias(f"{field}_{kind}")
            for kind in candidate_types
        )
    counts = frame.agg(*metrics).first()
    columns = []
    for field, name in zip(frame.columns, headers, strict=True):
        absent = counts[f"{field}_missing"]
        inferred = "empty" if absent == counts.rows else next(
            (kind for kind in candidate_types if counts[f"{field}_{kind}"] == 0), "text"
        )
        columns.append(ColumnProfile(name, inferred, absent, counts[f"{field}_distinct"]))
    return counts.rows, tuple(columns)


def validate(frame: DataFrame, rules: tuple[Rule, ...]) -> Validation:
    flags = {}
    metrics = [F.count("*").alias("rows")]
    for index, rule in enumerate(rules, start=1):
        rule_id = f"r{index}"
        fields = [F.col(frame.columns[column]) for column in rule.columns]
        if rule.kind in ("duplicate_row", "duplicate_key"):
            keys = fields if rule.kind == "duplicate_key" else [F.col(name) for name in frame.columns]
            if not keys:
                raise ValueError("Duplicate key rules need at least one column.")
            eligible = (
                reduce(and_, (~missing(field) for field in keys))
                if rule.kind == "duplicate_key"
                else F.lit(True)
            )
            failed = eligible & (F.count("*").over(Window.partitionBy(*keys)) > 1)
            metrics.append(
                F.count_distinct(F.when(F.col(rule_id), F.struct(*keys))).alias(f"{rule_id}_groups")
            )
        else:
            (value,) = fields
            eligible = F.lit(True) if rule.kind == "required" else ~missing(value)
            failed = missing(value) if rule.kind == "required" else eligible & ~_format(rule.kind, value)
        flags[rule_id] = failed
        flags[f"{rule_id}_eligible"] = eligible
        metrics.extend(
            [
                F.count_if(F.col(rule_id)).alias(rule_id),
                F.count_if(F.col(f"{rule_id}_eligible")).alias(f"{rule_id}_eligible"),
            ]
        )

    rule_ids = [f"r{index}" for index in range(1, len(rules) + 1)]
    failures = F.filter(
        F.array(*(F.when(F.col(rule_id), F.lit(rule_id)) for rule_id in rule_ids)),
        lambda item: item.isNotNull(),
    ).cast("array<string>")
    records = frame.withColumns(flags).withColumn("failed_rules", failures)
    counts = records.agg(*metrics, F.count_if(F.size("failed_rules") > 0).alias("affected")).first()
    findings = tuple(
        Finding(
            rule_id,
            rule,
            counts[f"{rule_id}_eligible"],
            counts[rule_id],
            counts[f"{rule_id}_groups"] if rule.kind in ("duplicate_row", "duplicate_key") else None,
        )
        for rule_id, rule in zip(rule_ids, rules, strict=True)
    )
    return Validation(records.select(*frame.columns, "failed_rules"), counts.rows, counts.affected, findings)
