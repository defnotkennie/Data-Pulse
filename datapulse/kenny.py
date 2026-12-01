"""Choose grounded remediation with Ollama and render Kenny's copy locally."""

import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from urllib.parse import urlsplit

from httpx import HTTPError
from ollama import Client, ResponseError
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from datapulse.quality import Finding, Validation
from datapulse.reporting import percent, rule_label

DEFAULT_MODEL = "qwen3:4b"
MAX_MODEL_FINDINGS = 12
PROMPT = (
    "You are Kenny, a data quality analyst. Choose the most important failed rule as the focus. "
    "Choose up to three distinct fixes in priority order. Use the action IDs supplied for each rule. "
    "Include the focus rule among your recommendations. Return the requested JSON only."
)

ROASTS = {
    "required": "This CSV left the important parts to the imagination.",
    "duplicate_row": "This CSV liked its first impression so much, it made it twice.",
    "duplicate_key": "These keys are supposed to be unique. Apparently they formed a club.",
    "email": "Some of these email addresses are going to need a forwarding address.",
    "date": "This CSV looked at the calendar and decided to improvise.",
    "decimal": "The number column has started accepting creative writing.",
}

ACTIONS = {
    "required": {
        "backfill": "Backfill missing values from the source, then require the field on import.",
        "review": "Set incomplete rows aside for review before downstream processing.",
    },
    "duplicate_row": {
        "deduplicate": "Confirm the identical rows are redundant, then keep one record per group.",
        "trace_retries": "Check whether the export appends the same rows after a retry.",
    },
    "duplicate_key": {
        "resolve_conflicts": "Compare records sharing each key and keep the one supported by the source.",
        "review_key": "Check whether the key needs another column to identify a record uniquely.",
    },
    "email": {
        "correct_address": "Correct flagged addresses using the source and rerun the check.",
        "validate_entry": "Validate address format before the next import.",
    },
    "date": {
        "verify_dates": "Verify the flagged dates against the source before converting to YYYY-MM-DD.",
        "standardize_dates": "Set one date format in the export and reject impossible calendar dates.",
    },
    "decimal": {
        "verify_amounts": "Confirm flagged values against the source and normalize decimal separators.",
        "numeric_field": "Check the export mapping and enforce a numeric field at entry.",
    },
}


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    rule_id: str = Field(max_length=20)
    action_id: str = Field(max_length=40)


class RemediationPlan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    focus_rule_id: str = Field(max_length=20)
    recommendations: list[Recommendation] = Field(min_length=1, max_length=3)


@dataclass(frozen=True)
class Summary:
    roast: str
    overview: str
    recommendations: tuple[str, ...]
    source: str


def _request_model(payload: dict) -> str:
    host = os.getenv("OLLAMA_HOST", "http://127.0.0.1:11434")
    if "://" not in host:
        host = f"http://{host}"
    endpoint = urlsplit(host)
    if (
        endpoint.scheme != "http"
        or endpoint.hostname not in {"127.0.0.1", "localhost", "::1"}
        or endpoint.username is not None
        or endpoint.path not in ("", "/")
        or endpoint.query
        or endpoint.fragment
    ):
        raise ValueError("Ollama must use a local HTTP endpoint.")
    model = os.getenv("OLLAMA_MODEL", DEFAULT_MODEL)
    if model.casefold().endswith(("-cloud", ":cloud")):
        raise ValueError("Kenny requires a local Ollama model.")

    with Client(host=host, timeout=60, trust_env=False) as client:
        response = client.chat(
            model=model,
            messages=[
                {"role": "system", "content": PROMPT},
                {"role": "user", "content": json.dumps(payload)},
            ],
            format=RemediationPlan.model_json_schema(),
            think=False,
            options={"temperature": 0, "num_predict": 240, "num_ctx": 4096},
        )
    return response.message.content or ""


def _payload(result: Validation, failed: tuple[Finding, ...]) -> dict:
    return {
        "rows": result.rows,
        "affected_rows": result.affected_rows,
        "findings": [
            {
                "rule_id": item.rule_id,
                "type": item.rule.kind,
                "columns": [f"c{column}" for column in item.rule.columns],
                "failed_rows": item.failed_rows,
                "eligible_rows": item.eligible_rows,
                "failure_rate": percent(item.failed_rows, item.eligible_rows),
                "allowed_actions": list(ACTIONS[item.rule.kind]),
            }
            for item in failed
        ],
    }


def summarize(
    result: Validation,
    headers: tuple[str, ...],
    request: Callable[[dict], str] = _request_model,
) -> Summary:
    failed = tuple(
        sorted(
            (item for item in result.findings if item.failed_rows),
            key=lambda item: -item.failed_rows,
        )
    )
    if not result.rows or not result.findings:
        return Summary("", "Run at least one rule on a CSV with data rows.", (), "Validation results")
    if not failed:
        return Summary(
            "I came prepared to roast this CSV. It passed every check.",
            f"All {result.rows:,} rows passed the enabled checks.",
            (),
            "Validation results",
        )

    candidates = failed[:MAX_MODEL_FINDINGS]
    known = {item.rule_id: item for item in candidates}
    try:
        plan = RemediationPlan.model_validate_json(request(_payload(result, candidates)))
        actions = {(item.rule_id, item.action_id) for item in plan.recommendations}
        if len(actions) != len(plan.recommendations) or not any(
            rule_id == plan.focus_rule_id for rule_id, _ in actions
        ):
            raise ValueError("Plan needs distinct actions and a recommended focus.")
        for item in plan.recommendations:
            if item.rule_id not in known or item.action_id not in ACTIONS[known[item.rule_id].rule.kind]:
                raise ValueError("Plan uses an unknown rule or action.")
        source = "Local Ollama"
    except (ConnectionError, HTTPError, ResponseError, ValidationError, ValueError):
        plan = RemediationPlan(
            focus_rule_id=failed[0].rule_id,
            recommendations=[
                Recommendation(rule_id=item.rule_id, action_id=next(iter(ACTIONS[item.rule.kind])))
                for item in failed[:3]
            ],
        )
        source = "Local templates"

    focus = known[plan.focus_rule_id]
    total = sum(item.failed_rows for item in failed)
    summary = (
        f"{result.affected_rows:,} of {result.rows:,} rows failed at least one check. "
        f"The checks recorded {total:,} rule failures. "
        f"Kenny flagged {rule_label(focus.rule, headers)} for review "
        f"({focus.failed_rows:,} of {focus.eligible_rows:,} eligible rows)."
    )
    recommendations = tuple(
        f"{rule_label(known[item.rule_id].rule, headers)}. "
        f"{ACTIONS[known[item.rule_id].rule.kind][item.action_id]}"
        for item in plan.recommendations
    )
    return Summary(ROASTS[focus.rule.kind], summary, recommendations, source)
