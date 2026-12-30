"""Ask the copilot a question from the terminal.

Usage:
    python -m src.copilot.ask "What was the DuoZone Air Fryer return rate in March 2026?"
"""

from __future__ import annotations

import argparse
import sys

from src.copilot import config
from src.copilot.context import build_schema_context
from src.copilot.execute import DatabaseBusyError, QueryResult, connect_read_only
from src.copilot.llm import BedrockClaude
from src.copilot.pipeline import CopilotResult, ask

MAX_PRINTED_ROWS = 20


def render_table(result: QueryResult) -> str:
    rows = [tuple(str(v) for v in row) for row in result.rows[:MAX_PRINTED_ROWS]]
    widths = [max(len(c), *(len(r[i]) for r in rows)) if rows else len(c) for i, c in enumerate(result.columns)]
    line = lambda values: "  ".join(v.ljust(w) for v, w in zip(values, widths))  # noqa: E731
    out = [line(result.columns), line(["-" * w for w in widths]), *(line(r) for r in rows)]
    hidden = len(result.rows) - len(rows)
    if hidden > 0 or result.truncated:
        out.append(f"... (showing {len(rows)} rows)")
    return "\n".join(out)


def render(result: CopilotResult) -> str:
    parts = []
    if result.sql:
        parts += ["SQL", result.sql, ""]
    if result.result is not None:
        parts += ["RESULT", render_table(result.result), ""]
    if result.assumptions:
        parts += ["ASSUMPTIONS", *(f"- {a}" for a in result.assumptions), ""]
    label = {"answered": "ANSWER", "clarify": "CLARIFICATION", "not_available": "NOT IN THE DATA", "failed": "ERROR"}
    parts += [label[result.status], result.message.replace("**", ""), ""]
    retries = sum(1 for a in result.attempts if a.error)
    parts.append(
        f"[{len(result.attempts)} attempts, {retries} repairs | "
        f"{result.input_tokens:,} input + {result.output_tokens:,} output tokens | ~${result.cost_usd:.3f}]"
    )
    return "\n".join(parts)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Ask your data a question in plain language.")
    parser.add_argument("question", help="The question, in quotes")
    args = parser.parse_args(argv)

    try:
        con = connect_read_only(config.DB_PATH)
        schema = build_schema_context(con, config.CATALOG_PATH)
        result = ask(args.question, BedrockClaude(), schema, con)
    except (FileNotFoundError, DatabaseBusyError, ValueError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except Exception as error:  # Bedrock access and credential errors
        if "AccessDenied" in type(error).__name__ or "AccessDenied" in str(error):
            print(f"Bedrock access error: {config.MODEL_ID} is not enabled for this account, or AWS credentials are missing.", file=sys.stderr)
            return 1
        raise
    print(render(result))
    return 0 if result.status != "failed" else 2


if __name__ == "__main__":
    raise SystemExit(main())
