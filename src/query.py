"""Runs one SQL query against the warehouse and prints the result.

Usage:
    python -m src.query "SELECT * FROM raw.products LIMIT 5"
"""
import sys

import duckdb

from src.data_gen.generate import DEFAULT_DB


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit('Usage: python -m src.query "<SQL>"')
    with duckdb.connect(str(DEFAULT_DB), read_only=True) as con:
        con.sql(sys.argv[1]).show(max_width=200)


if __name__ == "__main__":
    main()
