"""Streamlit dashboard for DataPulse."""

from hashlib import sha256
from pathlib import Path

import streamlit as st
from pyspark.sql import functions as F
from pyspark.errors import PySparkException

from datapulse.intake import CsvInputError, read_csv
from datapulse.kenny import summarize
from datapulse.quality import Rule, profile, validate
from datapulse.reporting import percent, report_csv, rule_label
from datapulse.spark import local_spark, to_dataframe

DEMO = Path(__file__).parent / "data" / "demo.csv"
PREVIEW_LIMIT = 100


@st.cache_resource
def spark():
    return local_spark()


@st.cache_data(max_entries=1)
def demo_content():
    return DEMO.read_bytes()


def rate_label(value):
    return "—" if value is None else f"{value:.1f}%"


def render_results(headers, profiles, result):
    st.header("Overview")
    total, affected, failures = st.columns(3)
    total.metric("Rows checked", f"{result.rows:,}")
    affected.metric("Affected rows", f"{result.affected_rows:,}", help=rate_label(percent(result.affected_rows, result.rows)))
    failures.metric("Rule failures", f"{sum(item.failed_rows for item in result.findings):,}")
    st.caption(f"{len(headers)} columns · {rate_label(percent(result.affected_rows, result.rows))} affected rows")

    st.header("Column profile")
    st.dataframe([
        {"Column": item.name, "Inferred type": item.inferred_type, "Missing": item.missing,
         "Missing rate": rate_label(percent(item.missing, result.rows)), "Distinct values": item.distinct}
        for item in profiles
    ], hide_index=True)
    missing = [{"Column": item.name, "Missing": item.missing} for item in profiles if item.missing]
    if missing:
        st.bar_chart(missing, x="Column", y="Missing", horizontal=True)

    st.header("Validation failures")
    if not result.findings:
        st.info("Choose at least one validation rule to check for failures.")
        return

    labels = {item.rule_id: rule_label(item.rule, headers) for item in result.findings}
    st.dataframe([
        {"Rule": labels[item.rule_id], "Eligible rows": item.eligible_rows, "Failed rows": item.failed_rows,
         "Failure rate": rate_label(percent(item.failed_rows, item.eligible_rows)), "Groups": item.groups}
        for item in result.findings
    ], hide_index=True)
    st.download_button("Download validation report", report_csv(result, headers), "datapulse-report.csv", "text/csv")

    failed = [item for item in result.findings if item.failed_rows]
    if not failed:
        st.success("No rows failed the selected rules.")
        return

    failed_columns = sorted({column for item in failed for column in item.rule.columns})
    column = st.selectbox(
        "Affected column", [None, *failed_columns],
        format_func=lambda value: "All columns" if value is None else headers[value],
    )
    relevant = [item for item in failed if column is None or column in item.rule.columns]
    selected = st.selectbox(
        "Failure rule", [None, *(item.rule_id for item in relevant)],
        format_func=lambda value: "All matching rules" if value is None else labels[value],
    )
    active = [selected] if selected else [item.rule_id for item in relevant]
    preview = result.records.where(
        F.arrays_overlap("failed_rules", F.array(*(F.lit(rule) for rule in active)))
    ).limit(PREVIEW_LIMIT + 1).collect()
    label_column = "Failed rules"
    while label_column in headers:
        label_column += " (validation)"
    st.dataframe([
        {**dict(zip(headers, row[:-1], strict=True)), label_column: ", ".join(labels[rule] for rule in row[-1])}
        for row in preview[:PREVIEW_LIMIT]
    ], hide_index=True)
    if len(preview) > PREVIEW_LIMIT:
        st.caption(f"Showing up to {PREVIEW_LIMIT} matching records.")


def render_kenny(headers, result):
    if not result.findings or not result.rows:
        return
    st.header("Kenny")
    if st.button("Generate Kenny's summary"):
        with st.spinner("Kenny is reviewing the findings…"):
            st.session_state.kenny_summary = summarize(result, headers)
    summary = st.session_state.get("kenny_summary")
    if summary:
        st.text(summary.roast)
        st.text(summary.overview)
        for index, action in enumerate(summary.recommendations, start=1):
            st.text(f"{index}. {action}")
        st.caption(summary.source)


def main():
    st.set_page_config(page_title="DataPulse", layout="wide")
    st.title("DataPulse")
    st.caption("Profile a CSV, check data quality, and review the rows that need attention.")
    uploaded = st.file_uploader("Upload a CSV", type="csv")
    use_demo = st.checkbox("Use the demo CSV", value=uploaded is None, disabled=uploaded is not None)
    if uploaded is None and not use_demo:
        st.session_state.pop("dataset", None)
        st.session_state.pop("analysis", None)
        st.session_state.pop("kenny_summary", None)
        return

    content = uploaded.getvalue() if uploaded is not None else demo_content()
    dataset_id = sha256(content).hexdigest()
    cached = st.session_state.get("dataset")
    if cached is None or cached[0] != dataset_id:
        st.session_state.pop("analysis", None)
        st.session_state.pop("kenny_summary", None)
        st.session_state.pop("dataset", None)
        try:
            dataset = read_csv(content)
        except CsvInputError as exc:
            st.error(str(exc))
            return
        st.session_state.dataset = (dataset_id, dataset)
    else:
        _, dataset = cached

    headers = dataset.headers
    indexes = list(range(len(headers)))
    demo = uploaded is None
    with st.form(f"rules-{dataset_id}"):
        st.header("Validation rules")
        required = st.multiselect("Required columns", indexes, default=[1] if demo else [], format_func=headers.__getitem__)
        duplicates = st.checkbox("Check full-row duplicates", value=True)
        keys = st.multiselect("Duplicate key columns", indexes, default=[0] if demo else [], format_func=headers.__getitem__)
        email = st.multiselect("Email columns", indexes, default=[2] if demo else [], format_func=headers.__getitem__)
        dates = st.multiselect("Date columns (YYYY-MM-DD)", indexes, default=[3] if demo else [], format_func=headers.__getitem__)
        decimals = st.multiselect("Decimal columns", indexes, default=[4] if demo else [], format_func=headers.__getitem__)
        run = st.form_submit_button("Run validation", type="primary")

    if run:
        st.session_state.pop("analysis", None)
        st.session_state.pop("kenny_summary", None)
        rules = []
        if duplicates:
            rules.append(Rule("duplicate_row"))
        if keys:
            rules.append(Rule("duplicate_key", tuple(keys)))
        rules.extend(Rule(kind, (index,)) for kind, columns in (
            ("required", required), ("email", email), ("date", dates), ("decimal", decimals)
        ) for index in columns)
        try:
            with st.spinner("Checking the CSV…"):
                frame = to_dataframe(spark(), dataset)
                _, profiles = profile(frame, headers)
                result = validate(frame, tuple(rules))
        except (OSError, PySparkException):
            st.error("Spark could not run the checks. Confirm that JAVA_HOME points to JDK 21 and retry.")
            return
        st.session_state.analysis = (dataset_id, profiles, result)

    if "analysis" in st.session_state:
        previous_id, profiles, result = st.session_state.analysis
        if previous_id == dataset_id:
            render_results(headers, profiles, result)
            render_kenny(headers, result)
        else:
            st.session_state.pop("analysis", None)


if __name__ == "__main__":
    main()
