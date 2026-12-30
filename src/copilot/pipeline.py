"""Question -> SQL -> validate -> run -> (repair on error) -> answer."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass

import duckdb

from src.copilot import config, prompts
from src.copilot.context import SchemaContext
from src.copilot.execute import QueryError, QueryResult, run_query
from src.copilot.llm import LLM, LLMReply
from src.copilot.validate import UnsafeSQLError, validate_sql

_RESPONSE_PATTERN = re.compile(r"<response>\s*(\{.*\})\s*</response>", re.DOTALL)
VALID_ACTIONS = {"sql", "clarify", "not_available"}


class ModelFormatError(ValueError):
    """The model did not reply in the expected JSON format."""


@dataclass(frozen=True)
class Attempt:
    sql: str
    error: str | None


@dataclass(frozen=True)
class CopilotResult:
    question: str
    status: str  # answered | clarify | not_available | failed
    message: str
    sql: str | None = None
    assumptions: tuple[str, ...] = ()
    result: QueryResult | None = None
    attempts: tuple[Attempt, ...] = ()
    input_tokens: int = 0
    output_tokens: int = 0

    @property
    def cost_usd(self) -> float:
        return (
            self.input_tokens * config.PRICE_PER_MTOK_INPUT
            + self.output_tokens * config.PRICE_PER_MTOK_OUTPUT
        ) / 1_000_000


@dataclass
class _Usage:
    input_tokens: int = 0
    output_tokens: int = 0

    def add(self, reply: LLMReply) -> LLMReply:
        self.input_tokens += reply.input_tokens
        self.output_tokens += reply.output_tokens
        return reply


def parse_model_response(text: str) -> dict:
    match = _RESPONSE_PATTERN.search(text)
    if not match:
        raise ModelFormatError("The reply has no <response> JSON block.")
    try:
        data = json.loads(match.group(1))
    except json.JSONDecodeError as error:
        raise ModelFormatError(f"Could not read the JSON: {error}") from error
    if data.get("action") not in VALID_ACTIONS:
        raise ModelFormatError(f"Bilinmeyen action: {data.get('action')!r}")
    if data["action"] == "sql" and not str(data.get("sql", "")).strip():
        raise ModelFormatError("action is sql but sql is empty.")
    return data


def format_result(result: QueryResult) -> str:
    header = " | ".join(result.columns)
    body = "\n".join(" | ".join(str(v) for v in row) for row in result.rows)
    note = f"\n(result truncated to {len(result.rows)} rows)" if result.truncated else ""
    return f"{header}\n{body}{note}" if body else f"{header}\n(no rows)"


def _generate_sql(
    question: str, llm: LLM, schema: SchemaContext, con: duckdb.DuckDBPyConnection, usage: _Usage
) -> tuple[dict, QueryResult | None, list[Attempt]]:
    """Generate, validate and run SQL. On error, send the error back to Claude to fix."""
    system = f"{prompts.SQL_INSTRUCTIONS}\n\n{schema.text}"
    messages: list[dict] = [{"role": "user", "content": question}]
    attempts: list[Attempt] = []

    for _ in range(config.MAX_REPAIRS + 1):
        reply = usage.add(llm.complete(system, messages))
        messages.append({"role": "assistant", "content": reply.text})
        try:
            data = parse_model_response(reply.text)
        except ModelFormatError as error:
            attempts.append(Attempt(sql="", error=str(error)))
            messages.append({"role": "user", "content": prompts.REPAIR_TEMPLATE.format(error=error)})
            continue
        if data["action"] != "sql":
            return data, None, attempts
        try:
            sql = validate_sql(data["sql"], set(schema.allowed_tables))
            result = run_query(con, sql)
        except (UnsafeSQLError, QueryError) as error:
            attempts.append(Attempt(sql=data["sql"], error=str(error)))
            messages.append({"role": "user", "content": prompts.REPAIR_TEMPLATE.format(error=error)})
            continue
        attempts.append(Attempt(sql=sql, error=None))
        return {**data, "sql": sql}, result, attempts

    return {"action": "failed"}, None, attempts


def ask(question: str, llm: LLM, schema: SchemaContext, con: duckdb.DuckDBPyConnection) -> CopilotResult:
    question = question.strip()
    if not question:
        raise ValueError("The question cannot be empty.")
    usage = _Usage()
    data, result, attempts = _generate_sql(question, llm, schema, con, usage)
    tokens = {"input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens}

    if data["action"] == "failed":
        last_error = attempts[-1].error if attempts else "unknown"
        return CopilotResult(
            question, "failed", f"Could not write a working query in {len(attempts)} attempts. Last error: {last_error}",
            attempts=tuple(attempts), **tokens,
        )
    if data["action"] in ("clarify", "not_available"):
        return CopilotResult(question, data["action"], data.get("message", ""), attempts=tuple(attempts), **tokens)

    assumptions = tuple(str(a) for a in data.get("assumptions", []))
    reply = usage.add(
        llm.complete(
            prompts.ANSWER_INSTRUCTIONS,
            [{"role": "user", "content": prompts.answer_prompt(question, data["sql"], list(assumptions), format_result(result))}],
        )
    )
    return CopilotResult(
        question=question,
        status="answered",
        message=reply.text.strip(),
        sql=data["sql"],
        assumptions=assumptions,
        result=result,
        attempts=tuple(attempts),
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
    )
