from datetime import date

import pandas as pd
import pytest

from src.data_gen import stories
from src.data_gen.catalog import DE_DTC_LAUNCH, PRODUCTS
from src.data_gen.generate import build_tables


@pytest.fixture(scope="module")
def tables() -> dict[str, pd.DataFrame]:
    return build_tables(seed=7)


def monthly_return_rate(tables, sku: str, month: str) -> float:
    sales, returns = tables["sales_weekly"], tables["returns"]
    in_month = lambda df: df[(df.sku == sku) & (df.week_start.astype(str).str.startswith(month))]
    return in_month(returns).units_returned.sum() / in_month(sales).units_sold.sum()


def test_same_seed_gives_same_data(tables):
    again = build_tables(seed=7)
    pd.testing.assert_frame_equal(tables["sales_weekly"], again["sales_weekly"])


def test_amounts_are_never_negative_and_net_equals_gross_minus_discount(tables):
    sales = tables["sales_weekly"]
    assert (sales[["units_sold", "gross_sales", "discount_amount", "net_sales"]] >= 0).all().all()
    assert ((sales.gross_sales - sales.discount_amount - sales.net_sales).abs() < 0.02).all()


def test_no_sales_before_a_product_launches(tables):
    launches = {p.sku: p.launch_date for p in PRODUCTS}
    sales = tables["sales_weekly"]
    assert (sales.week_start >= sales.sku.map(launches)).all()


def test_german_dtc_sells_only_after_launch(tables):
    sales = tables["sales_weekly"]
    de_dtc = sales[(sales.region == "DE") & (sales.channel == "Direct (DTC)")]
    assert not de_dtc.empty
    assert (de_dtc.week_start >= DE_DTC_LAUNCH).all()


def test_story_coating_defect_triples_returns_and_names_the_coating(tables):
    before = monthly_return_rate(tables, stories.COATING_SKU, "2026-01")
    during = monthly_return_rate(tables, stories.COATING_SKU, "2026-03")
    assert during > 2.5 * before
    returns = tables["returns"]
    march = returns[(returns.sku == stories.COATING_SKU) & returns.week_start.astype(str).str.startswith("2026-03")]
    coating = march[march.reason == stories.COATING_REASON].units_returned.sum()
    assert coating / march.units_returned.sum() > 0.45


def test_story_stockout_hits_amazon_us_only(tables):
    sales = tables["sales_weekly"]
    sku = sales[(sales.sku == stories.STOCKOUT_SKU) & (sales.region == "US")]
    weekly = lambda channel, week: sku[(sku.channel == channel) & (sku.week_start == week)].units_sold.sum()
    assert weekly("Amazon", date(2026, 5, 18)) < 0.1 * weekly("Amazon", date(2026, 4, 20))
    assert weekly("Walmart", date(2026, 5, 18)) > 0.5 * weekly("Walmart", date(2026, 4, 20))


def test_story_black_friday_2026_sells_more_ninjas_units_for_less_margin(tables):
    sales = tables["sales_weekly"].merge(tables["products"], on="sku")
    ninjas = sales[sales.brand == "Ninjas"]

    def week_totals(week: date) -> tuple[int, float]:
        rows = ninjas[ninjas.week_start == week]
        return rows.units_sold.sum(), (rows.net_sales - rows.units_sold * rows.unit_cost).sum()

    units_2025, margin_2025 = week_totals(date(2025, 11, 24))
    units_2026, margin_2026 = week_totals(date(2026, 11, 23))
    assert units_2026 > units_2025
    assert margin_2026 < margin_2025
