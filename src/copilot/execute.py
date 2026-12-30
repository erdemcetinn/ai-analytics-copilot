"""Runs SQL on a locked-down connection.

A second layer of protection on top of the validator:
- read_only: nothing can be written to the database.
- enable_external_access=false: no file reads or writes, no network, no ATTACH.
- lock_configuration: a query cannot turn these settings back on.
- Timeout: long-running queries are interrupted.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from pathlib import Path

import duckdb

from src.copilot import config


class QueryError(RuntimeError):
    """The query failed while running. The message is sent back to Claude to fix."""


class DatabaseBusyError(RuntimeError):
    """The database file is open in another program."""


@dataclass(frozen=True)
class QueryResult:
    columns: tuple[str, ...]
    rows: tuple[tuple, ...]
    truncated: bool


def connect_read_only(db_path: Path) -> duckdb.DuckDBPyConnection:
    if not db_path.exists():
        raise FileNotFoundError(f"{db_path} not found. Run first: python -m src.data_gen.generate, then dbt build")
    try:
        return duckdb.connect(
            str(db_path),
            read_only=True,
            config={"enable_external_access": False, "lock_configuration": True},
        )
    except duckdb.IOException as error:
        if "lock" in str(error).lower():
            raise DatabaseBusyError(
                f"{db_path} is open in another program (DuckDB UI or CLI). Close it and try again."
            ) from error
        raise


def run_query(
    con: duckdb.DuckDBPyConnection,
    sql: str,
    max_rows: int = config.MAX_RESULT_ROWS,
    timeout_seconds: float = config.QUERY_TIMEOUT_SECONDS,
) -> QueryResult:
    timer = threading.Timer(timeout_seconds, con.interrupt)
    timer.start()
    try:
        cursor = con.execute(sql)
        columns = tuple(d[0] for d in cursor.description or ())
        rows = cursor.fetchmany(max_rows + 1)
    except duckdb.InterruptException as error:
        raise QueryError(f"The query did not finish within {timeout_seconds} seconds and was stopped.") from error
    except duckdb.Error as error:
        raise QueryError(str(error)) from error
    finally:
        timer.cancel()
    return QueryResult(columns=columns, rows=tuple(rows[:max_rows]), truncated=len(rows) > max_rows)
