"""Builds table cards for the copilot from the dbt manifest.

One card = one table: description, columns (type + description), metrics and
relationships to other tables. Only models tagged "copilot" in dbt become cards.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

COPILOT_TAG = "copilot"
_REF_PATTERN = re.compile(r"ref\(\s*['\"]([^'\"]+)['\"]\s*\)")


@dataclass(frozen=True)
class Column:
    name: str
    data_type: str
    description: str


@dataclass(frozen=True)
class Metric:
    name: str
    label: str
    sql: str
    description: str


@dataclass(frozen=True)
class Relationship:
    column: str
    to_table: str
    to_column: str


@dataclass(frozen=True)
class TableCard:
    table: str
    description: str
    columns: tuple[Column, ...]
    metrics: tuple[Metric, ...]
    relationships: tuple[Relationship, ...]

    def to_text(self) -> str:
        lines = [f"TABLE {self.table}", self.description, "COLUMNS"]
        width = max((len(c.name) for c in self.columns), default=0)
        for col in self.columns:
            lines.append(f"  {col.name.ljust(width)}  {col.data_type:<14} {col.description}".rstrip())
        if self.metrics:
            lines.append("METRICS")
            for m in self.metrics:
                note = f"  ({m.description})" if m.description else ""
                lines.append(f"  {m.name} = {m.sql}{note}")
        if self.relationships:
            lines.append("RELATIONSHIPS")
            for r in self.relationships:
                lines.append(f"  {r.column} → {r.to_table}.{r.to_column}")
        return "\n".join(lines)


def table_name(node: dict) -> str:
    return f"{node['schema']}.{node['name']}"


def copilot_models(manifest: dict) -> list[dict]:
    return [
        node
        for node in manifest["nodes"].values()
        if node["resource_type"] == "model" and COPILOT_TAG in node.get("tags", [])
    ]


def _metrics(node: dict) -> tuple[Metric, ...]:
    raw = node.get("config", {}).get("meta", {}).get("metrics", {})
    return tuple(
        Metric(
            name=name,
            label=spec.get("label", name),
            sql=spec["sql"],
            description=spec.get("description", ""),
        )
        for name, spec in raw.items()
    )


def _relationships(manifest: dict, node: dict) -> tuple[Relationship, ...]:
    """Only relationships that point to other copilot-tagged tables."""
    by_name = {n["name"]: n for n in copilot_models(manifest)}
    found = []
    for test in manifest["nodes"].values():
        meta = test.get("test_metadata") or {}
        if meta.get("name") != "relationships" or test.get("attached_node") != node["unique_id"]:
            continue
        match = _REF_PATTERN.search(meta["kwargs"].get("to", ""))
        target = by_name.get(match.group(1)) if match else None
        if target is None:
            continue
        found.append(Relationship(test["column_name"], table_name(target), meta["kwargs"]["field"]))
    return tuple(sorted(found, key=lambda r: (r.column, r.to_table)))


def _columns(node: dict, types: dict[str, str]) -> tuple[Column, ...]:
    """Column order and types come from the database, descriptions from dbt."""
    documented = node.get("columns", {})
    names = list(types) or list(documented)
    return tuple(
        Column(
            name=name,
            data_type=types.get(name, ""),
            description=(documented.get(name) or {}).get("description", ""),
        )
        for name in names
    )


def build_cards(manifest: dict, column_types: dict[str, dict[str, str]]) -> list[TableCard]:
    """column_types: {"marts.fct_product_weekly": {"week_start": "DATE", ...}}"""
    cards = []
    for node in copilot_models(manifest):
        name = table_name(node)
        cards.append(
            TableCard(
                table=name,
                description=" ".join(node.get("description", "").split()),
                columns=_columns(node, column_types.get(name, {})),
                metrics=_metrics(node),
                relationships=_relationships(manifest, node),
            )
        )
    return sorted(cards, key=lambda c: c.table)
