"""Copilot tests. A fake LLM that replays canned replies stands in for Claude."""

import json

import duckdb
import pytest

from src.copilot.context import SchemaContext
from src.copilot.execute import QueryError, connect_read_only, run_query
from src.copilot.llm import LLMReply
from src.copilot.pipeline import ModelFormatError, ask, parse_model_response
from src.copilot.validate import UnsafeSQLError, format_sql, validate_sql

ALLOWED = {"marts.sales", "staging.returns"}


class FakeLLM:
    def __init__(self, replies: list[str]) -> None:
        self._replies = list(replies)
        self.calls: list[list[dict]] = []

    def complete(self, system: str, messages: list[dict]) -> LLMReply:
        self.calls.append(list(messages))
        return LLMReply(text=self._replies.pop(0), input_tokens=100, output_tokens=10)


def sql_reply(sql: str) -> str:
    return f'<response>{json.dumps({"action": "sql", "sql": sql, "assumptions": ["an assumption"]})}</response>'


@pytest.fixture()
def db(tmp_path):
    path = tmp_path / "warehouse.duckdb"
    con = duckdb.connect(str(path))
    con.execute("CREATE SCHEMA marts; CREATE TABLE marts.sales AS SELECT 'A' AS sku, 10 AS units")
    con.close()
    return path


@pytest.fixture()
def con(db):
    connection = connect_read_only(db)
    yield connection
    connection.close()


SCHEMA = SchemaContext(text="TABLE marts.sales", allowed_tables=frozenset(ALLOWED))


# --- validate_sql ---------------------------------------------------------------

@pytest.mark.parametrize(
    "sql",
    [
        "SELECT * FROM marts.sales",
        "WITH x AS (SELECT * FROM marts.sales) SELECT * FROM x",
        "SELECT sku FROM marts.sales UNION ALL SELECT sku FROM staging.returns",
        "SELECT * FROM marts.sales;",
    ],
)
def test_validator_accepts_read_only_queries_on_allowed_tables(sql):
    assert validate_sql(sql, ALLOWED)


@pytest.mark.parametrize(
    "sql, reason",
    [
        ("DROP TABLE marts.sales", "SELECT"),
        ("SELECT 1; DROP TABLE marts.sales", "single statement"),
        ("SELECT * FROM raw.sales_weekly", "Table not allowed"),
        ("SELECT * FROM sales", "Table not allowed"),
        ("SELECT (SELECT count(*) FROM raw.returns) FROM marts.sales", "raw.returns"),
        ("SELECT * FROM read_csv('/etc/hosts')", "Table functions"),
        ("INSERT INTO marts.sales SELECT * FROM marts.sales", "SELECT"),
        ("ATTACH 'other.db'", "SELECT"),
        ("", "empty"),
    ],
)
def test_validator_rejects_unsafe_queries(sql, reason):
    with pytest.raises(UnsafeSQLError, match=reason):
        validate_sql(sql, ALLOWED)


# --- execute ----------------------------------------------------------------------

def test_executor_blocks_file_access_even_if_validator_is_bypassed(con):
    with pytest.raises(QueryError, match="Permission"):
        run_query(con, "SELECT * FROM read_text('/etc/hosts')")


def test_executor_cannot_reenable_external_access(con):
    with pytest.raises(QueryError):
        run_query(con, "SET enable_external_access = true")


def test_executor_cannot_write(con):
    with pytest.raises(QueryError):
        run_query(con, "CREATE TABLE marts.hack AS SELECT 1")


def test_executor_truncates_large_results(con):
    result = run_query(con, "SELECT * FROM range(10)", max_rows=3)

    assert len(result.rows) == 3
    assert result.truncated


# --- parse_model_response -----------------------------------------------------------

def test_parse_rejects_reply_without_response_block():
    with pytest.raises(ModelFormatError):
        parse_model_response("SELECT 1")


def test_parse_rejects_unknown_action():
    with pytest.raises(ModelFormatError):
        parse_model_response('<response>{"action": "delete"}</response>')


# --- pipeline ------------------------------------------------------------------------

def test_answers_when_first_sql_works(con):
    llm = FakeLLM([sql_reply("SELECT sum(units) AS units FROM marts.sales"), "10 units were sold."])

    result = ask("How many units?", llm, SCHEMA, con)

    assert result.status == "answered"
    assert result.result.rows == ((10,),)
    assert result.message == "10 units were sold."
    assert result.assumptions == ("an assumption",)


def test_repairs_sql_after_error_and_sends_error_back(con):
    llm = FakeLLM([
        sql_reply("SELECT sum(unitz) FROM marts.sales"),
        sql_reply("SELECT sum(units) AS units FROM marts.sales"),
        "10 units.",
    ])

    result = ask("How many units?", llm, SCHEMA, con)

    assert result.status == "answered"
    assert [a.error is None for a in result.attempts] == [False, True]
    assert "unitz" in llm.calls[1][-1]["content"]


def test_repairs_sql_that_uses_forbidden_table(con):
    llm = FakeLLM([sql_reply("SELECT * FROM raw.sales_weekly"), sql_reply("SELECT * FROM marts.sales"), "ok"])

    result = ask("Sales?", llm, SCHEMA, con)

    assert result.status == "answered"
    assert "Table not allowed" in result.attempts[0].error


def test_gives_up_after_max_repairs(con):
    llm = FakeLLM([sql_reply("SELECT nope FROM marts.sales")] * 3)

    result = ask("?", llm, SCHEMA, con)

    assert result.status == "failed"
    assert len(result.attempts) == 3


def test_returns_clarifying_question_without_running_sql(con):
    llm = FakeLLM(['<response>{"action": "clarify", "message": "Which year?"}</response>'])

    result = ask("What are sales?", llm, SCHEMA, con)

    assert result.status == "clarify"
    assert result.message == "Which year?"
    assert result.sql is None


def test_rejects_empty_question(con):
    with pytest.raises(ValueError):
        ask("   ", FakeLLM([]), SCHEMA, con)


def test_format_sql_puts_clauses_on_their_own_lines():
    sql = "select p.product_name, sum(f.units_sold) as units from marts.fct_product_weekly f join marts.dim_products p on f.sku = p.sku group by 1"

    pretty = format_sql(sql)

    assert len(pretty.splitlines()) > 3
    assert pretty.splitlines()[0].strip().upper() == "SELECT"


def test_format_sql_returns_the_original_when_it_cannot_parse():
    assert format_sql("not sql (") == "not sql ("
