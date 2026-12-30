"""AI Analytics Copilot web UI.

Run:
    streamlit run app.py
"""

from __future__ import annotations

from decimal import Decimal

import pandas as pd
import streamlit as st

from src.copilot import config
from src.copilot.charts import build_figure, choose_chart, column_kinds, is_measure
from src.copilot.context import SchemaContext, build_schema_context
from src.copilot.execute import DatabaseBusyError, QueryResult, connect_read_only
from src.copilot.llm import BedrockClaude
from src.copilot.pipeline import CopilotResult, ask
from src.copilot.validate import format_sql

EXAMPLE_QUESTIONS = (
    "What was the DuoZone Air Fryer return rate in March 2026?",
    "How did monthly net sales change by brand in 2026?",
    "What were the top 10 products in Germany in 2026?",
    "Compare Ninjas' Black Friday 2026 week with last year.",
    "How did Stratus Cordless weekly sales on Amazon US go in 2026?",
)

st.set_page_config(page_title="AI Analytics Copilot", page_icon="📊", layout="wide")


@st.cache_resource
def get_llm() -> BedrockClaude:
    return BedrockClaude()


@st.cache_resource
def get_schema() -> SchemaContext:
    con = connect_read_only(config.DB_PATH)
    try:
        return build_schema_context(con, config.CATALOG_PATH)
    finally:
        con.close()


def run_question(question: str) -> CopilotResult:
    # Each question opens its own connection: DuckDB connections must not be shared across threads.
    con = connect_read_only(config.DB_PATH)
    try:
        return ask(question, get_llm(), get_schema(), con)
    finally:
        con.close()


def to_dataframe(result: QueryResult) -> pd.DataFrame:
    rows = [[float(v) if isinstance(v, Decimal) else v for v in row] for row in result.rows]
    return pd.DataFrame(rows, columns=list(result.columns))


def number_columns(result: QueryResult) -> dict:
    """Thousands separators for measures; ids and years stay plain."""
    return {
        name: st.column_config.NumberColumn(format="localized")
        for name, kind in column_kinds(result).items()
        if kind == "number" and is_measure(name)
    }


def format_number(value: object) -> str:
    if isinstance(value, (int, float, Decimal)):
        number = float(value)
        return f"{number:,.0f}" if number.is_integer() else f"{number:,.2f}"
    return str(value)


def show_result(result: CopilotResult, key: str) -> None:
    if result.status == "clarify":
        st.info(result.message, icon="❓")
    elif result.status == "not_available":
        st.warning(result.message, icon="🚫")
    elif result.status == "failed":
        st.error(result.message)
    else:
        st.markdown(result.message.replace("**", ""))

    if result.result is not None and result.result.rows:
        spec = choose_chart(result.result)
        if spec and spec.kind == "kpi":
            columns = st.columns(len(spec.values))
            row = result.result.rows[0]
            for column, name in zip(columns, spec.values):
                column.metric(name, format_number(row[result.result.columns.index(name)]))
        elif spec:
            st.plotly_chart(build_figure(result.result, spec), width="stretch", key=f"chart-{key}")

        with st.expander(f"Result table ({len(result.result.rows)} rows)", expanded=spec is None):
            st.dataframe(
                to_dataframe(result.result),
                width="stretch",
                hide_index=True,
                column_config=number_columns(result.result),
            )
            if result.result.truncated:
                st.caption(f"Result truncated to {config.MAX_RESULT_ROWS} rows.")

    if result.sql:
        with st.expander("SQL and assumptions"):
            st.code(format_sql(result.sql), language="sql")
            for assumption in result.assumptions:
                st.markdown(f"- {assumption}")

    attempts = len(result.attempts)
    repairs = sum(1 for a in result.attempts if a.error)
    st.caption(
        f"{attempts} {'attempt' if attempts == 1 else 'attempts'}, "
        f"{repairs} {'repair' if repairs == 1 else 'repairs'} · "
        f"{result.input_tokens + result.output_tokens:,} tokens · ~${result.cost_usd:.3f}"
    )


def sidebar() -> str | None:
    with st.sidebar:
        st.header("📊 AI Analytics Copilot")
        st.caption("Ask questions about Sharkie and Ninjas sales data in plain language.")
        st.subheader("Example questions")
        clicked = None
        for question in EXAMPLE_QUESTIONS:
            if st.button(question, width="stretch"):
                clicked = question
        total = sum(r.cost_usd for _, r in st.session_state.history)
        st.divider()
        st.caption(f"Model: {config.MODEL_ID}")
        st.caption(f"Session cost: ~${total:.3f}")
        if st.button("Clear chat", width="stretch"):
            st.session_state.history = []
            st.rerun()
        return clicked


def main() -> None:
    st.session_state.setdefault("history", [])
    clicked = sidebar()

    st.title("Ask your data")
    for index, (question, result) in enumerate(st.session_state.history):
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            show_result(result, key=str(index))

    typed = st.chat_input("e.g. Which 5 products had the most returns in 2026?")
    question = typed or clicked
    if not question:
        return

    with st.chat_message("user"):
        st.markdown(question)
    with st.chat_message("assistant"):
        try:
            with st.spinner("Writing and running SQL..."):
                result = run_question(question)
        except (FileNotFoundError, DatabaseBusyError, ValueError) as error:
            st.error(str(error))
            return
        except Exception as error:  # includes Bedrock access errors
            if "AccessDenied" in str(error):
                st.error(f"Bedrock access error: {config.MODEL_ID} is not enabled for this account.")
                return
            st.error(f"Unexpected error: {error}")
            return
        show_result(result, key="new")
    st.session_state.history.append((question, result))
    st.rerun()  # refresh the session cost in the sidebar


main()
