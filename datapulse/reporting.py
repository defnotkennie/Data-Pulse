"""Labels and CSV reports for the validation dashboard."""

import csv
import io

from datapulse.quality import Rule, Validation

RULE_LABELS = {
    "required": "Missing value",
    "duplicate_row": "Full-row duplicate",
    "duplicate_key": "Duplicate key",
    "email": "Invalid email",
    "date": "Invalid date",
    "decimal": "Invalid decimal",
}


def percent(count: int, total: int) -> float | None:
    return 100 * count / total if total else None


def rule_label(rule: Rule, headers: tuple[str, ...]) -> str:
    name = RULE_LABELS[rule.kind]
    return f"{name} ({', '.join(headers[index] for index in rule.columns)})" if rule.columns else name


def report_csv(result: Validation, headers: tuple[str, ...]) -> str:
    output = io.StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(("Rule ID", "Rule", "Columns", "Eligible rows", "Failed rows", "Failure rate (%)", "Groups"))
    for item in result.findings:
        columns = ", ".join(headers[index] for index in item.rule.columns)
        # Spreadsheet software can execute formulas embedded in untrusted column headers.
        if columns.lstrip().startswith(("=", "+", "-", "@")) or columns.startswith(("\t", "\r", "\n")):
            columns = "'" + columns
        rate = percent(item.failed_rows, item.eligible_rows)
        writer.writerow((
            item.rule_id, RULE_LABELS[item.rule.kind], columns, item.eligible_rows, item.failed_rows,
            f"{rate:.2f}" if rate is not None else None, item.groups,
        ))
    return output.getvalue()
