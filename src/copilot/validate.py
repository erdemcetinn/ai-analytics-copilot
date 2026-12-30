"""SQL safety check: parses the query before it runs and enforces the rules.

Rules:
- Exactly one statement.
- Read only (SELECT, WITH ... SELECT, UNION). No deletes, writes or settings changes.
- Only catalog tables, schema-qualified (e.g. marts.fct_product_weekly).
"""

from __future__ import annotations

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError

READ_ONLY_ROOTS = (exp.Select, exp.Union, exp.Intersect, exp.Except)


class UnsafeSQLError(ValueError):
    """The query breaks a safety rule."""


def _cte_names(tree: exp.Expression) -> set[str]:
    return {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}


def _referenced_tables(tree: exp.Expression) -> set[str]:
    ctes = _cte_names(tree)
    tables = set()
    for table in tree.find_all(exp.Table):
        if not table.name:
            continue  # table function in FROM, rejected separately below
        if not table.db and table.name.lower() in ctes:
            continue  # CTE defined with WITH
        tables.add(f"{table.db}.{table.name}".lower() if table.db else table.name.lower())
    return tables


def validate_sql(sql: str, allowed_tables: set[str]) -> str:
    """Return the cleaned query if it is safe, otherwise raise UnsafeSQLError."""
    cleaned = sql.strip().rstrip(";").strip()
    if not cleaned:
        raise UnsafeSQLError("The query is empty.")
    try:
        statements = [s for s in sqlglot.parse(cleaned, read="duckdb") if s is not None]
    except ParseError as error:
        raise UnsafeSQLError(f"Could not parse the query: {error}") from error
    if len(statements) != 1:
        raise UnsafeSQLError("Only a single statement is allowed.")

    tree = statements[0]
    if not isinstance(tree, READ_ONLY_ROOTS):
        raise UnsafeSQLError(f"Only SELECT queries are allowed, this is a {tree.key.upper()}.")
    if any(isinstance(node, exp.Table) and not node.name for node in tree.find_all(exp.Table)):
        raise UnsafeSQLError("Table functions in FROM (file reads etc.) are not allowed.")

    allowed = {t.lower() for t in allowed_tables}
    unknown = sorted(_referenced_tables(tree) - allowed)
    if unknown:
        raise UnsafeSQLError(
            f"Table not allowed: {', '.join(unknown)}. Allowed tables: {', '.join(sorted(allowed))}"
        )
    return cleaned


def format_sql(sql: str) -> str:
    """Readable multi-line SQL for display. Returns the input unchanged if it cannot be parsed."""
    try:
        return sqlglot.transpile(sql, read="duckdb", write="duckdb", pretty=True)[0]
    except ParseError:
        return sql
