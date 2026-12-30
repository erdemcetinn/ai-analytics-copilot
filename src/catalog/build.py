"""Builds the catalog: dbt manifest + DuckDB column types -> data/catalog.json

Usage:
    python -m src.catalog.build            # write the cards and print them
    python -m src.catalog.build --quiet    # write only
"""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

import duckdb

from src.catalog.cards import TableCard, build_cards, copilot_models, table_name

MANIFEST_PATH = Path("dbt/target/manifest.json")
DB_PATH = Path("data/warehouse.duckdb")
CATALOG_PATH = Path("data/catalog.json")


def load_manifest(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"{path} not found. Run first: cd dbt && dbt build")
    return json.loads(path.read_text())


def read_column_types(db_path: Path, tables: list[str]) -> dict[str, dict[str, str]]:
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        result: dict[str, dict[str, str]] = {}
        for table in tables:
            schema, name = table.split(".")
            rows = con.execute(
                "SELECT column_name, data_type FROM information_schema.columns "
                "WHERE table_schema = ? AND table_name = ? ORDER BY ordinal_position",
                [schema, name],
            ).fetchall()
            if not rows:
                raise LookupError(f"{table} is not in the database. Run first: cd dbt && dbt build")
            result[table] = dict(rows)
        return result
    finally:
        con.close()


def write_catalog(cards: list[TableCard], path: Path) -> None:
    payload = [{**asdict(card), "text": card.to_text()} for card in cards]
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    manifest = load_manifest(MANIFEST_PATH)
    tables = [table_name(n) for n in copilot_models(manifest)]
    cards = build_cards(manifest, read_column_types(DB_PATH, tables))
    write_catalog(cards, CATALOG_PATH)

    if not args.quiet:
        print("\n\n".join(card.to_text() for card in cards))
    print(f"\n{len(cards)} cards -> {CATALOG_PATH}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
