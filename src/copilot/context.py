"""What Claude knows about the data: table cards + real values read from the data.

Cards describe table structure. Real values (date range, product names, channel
names, return reasons) stop Claude from guessing names.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import duckdb


@dataclass(frozen=True)
class SchemaContext:
    text: str
    allowed_tables: frozenset[str]


def load_cards(catalog_path: Path) -> list[dict]:
    if not catalog_path.exists():
        raise FileNotFoundError(f"{catalog_path} not found. Run first: python -m src.catalog.build")
    return json.loads(catalog_path.read_text())


def _rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[tuple]:
    return con.execute(sql).fetchall()


def data_facts(con: duckdb.DuckDBPyConnection) -> str:
    (first_week, last_week), = _rows(
        con, "SELECT min(week_start), max(week_start) FROM marts.fct_product_weekly"
    )
    products = _rows(
        con, "SELECT sku, product_name, brand, subcategory FROM marts.dim_products ORDER BY sku"
    )
    channels = _rows(con, "SELECT channel, region FROM marts.dim_channels ORDER BY region, channel")
    reasons = _rows(con, "SELECT DISTINCT return_reason FROM staging.stg_returns ORDER BY 1")

    lines = [
        "REAL VALUES FROM THE DATA",
        f"Data range: weeks from {first_week} to {last_week} (weekly data, weeks start on Monday).",
        f"Interpret 'this month', 'last month', 'last week' relative to the latest data week ({last_week}), not today.",
        "A week belongs to the month its week_start falls in.",
        "",
        "Products (sku | name | brand | subcategory):",
        *[f"  {sku} | {name} | {brand} | {sub}" for sku, name, brand, sub in products],
        "",
        "Channels (channel | region):",
        *[f"  {channel} | {region}" for channel, region in channels],
        "",
        "Return reasons (return_reason): " + ", ".join(r for (r,) in reasons),
    ]
    return "\n".join(lines)


def build_schema_context(con: duckdb.DuckDBPyConnection, catalog_path: Path) -> SchemaContext:
    cards = load_cards(catalog_path)
    text = "\n\n".join([*(card["text"] for card in cards), data_facts(con)])
    return SchemaContext(text=text, allowed_tables=frozenset(card["table"] for card in cards))
