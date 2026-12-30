from src.catalog.cards import build_cards


def _model(name: str, schema: str, tags: list[str], **extra: object) -> dict:
    return {
        "resource_type": "model",
        "unique_id": f"model.p.{name}",
        "name": name,
        "schema": schema,
        "tags": tags,
        "description": extra.get("description", ""),
        "columns": extra.get("columns", {}),
        "config": {"meta": extra.get("meta", {})},
    }


def _relationship_test(model: str, column: str, to: str) -> dict:
    return {
        "resource_type": "test",
        "unique_id": f"test.p.rel_{model}_{column}_{to}",
        "attached_node": f"model.p.{model}",
        "column_name": column,
        "test_metadata": {"name": "relationships", "kwargs": {"to": f"ref('{to}')", "field": column}},
    }


def _manifest() -> dict:
    nodes = [
        _model(
            "fct_sales",
            "marts",
            ["copilot"],
            description="Sales.\n  One row = one week.",
            columns={"sku": {"description": "Product code."}},
            meta={"metrics": {"net_sales": {"label": "Net", "sql": "sum(net)", "description": "Revenue."}}},
        ),
        _model("dim_products", "marts", ["copilot"]),
        _model("stg_products", "staging", []),
        _relationship_test("fct_sales", "sku", "dim_products"),
        _relationship_test("fct_sales", "sku", "stg_products"),
    ]
    return {"nodes": {n["unique_id"]: n for n in nodes}}


TYPES = {
    "marts.fct_sales": {"week_start": "DATE", "sku": "VARCHAR"},
    "marts.dim_products": {"sku": "VARCHAR"},
}


def test_only_copilot_tagged_models_become_cards():
    cards = build_cards(_manifest(), TYPES)

    assert [c.table for c in cards] == ["marts.dim_products", "marts.fct_sales"]


def test_columns_take_order_and_type_from_database_and_description_from_dbt():
    card = next(c for c in build_cards(_manifest(), TYPES) if c.table == "marts.fct_sales")

    assert [(c.name, c.data_type, c.description) for c in card.columns] == [
        ("week_start", "DATE", ""),
        ("sku", "VARCHAR", "Product code."),
    ]


def test_description_whitespace_is_collapsed():
    card = next(c for c in build_cards(_manifest(), TYPES) if c.table == "marts.fct_sales")

    assert card.description == "Sales. One row = one week."


def test_metrics_are_read_from_meta():
    card = next(c for c in build_cards(_manifest(), TYPES) if c.table == "marts.fct_sales")

    assert [(m.name, m.sql) for m in card.metrics] == [("net_sales", "sum(net)")]


def test_relationships_to_non_copilot_tables_are_dropped():
    card = next(c for c in build_cards(_manifest(), TYPES) if c.table == "marts.fct_sales")

    assert [(r.column, r.to_table) for r in card.relationships] == [("sku", "marts.dim_products")]


def test_text_card_contains_every_section():
    card = next(c for c in build_cards(_manifest(), TYPES) if c.table == "marts.fct_sales")

    text = card.to_text()

    for expected in ["TABLE marts.fct_sales", "COLUMNS", "METRICS", "net_sales = sum(net)", "RELATIONSHIPS"]:
        assert expected in text
