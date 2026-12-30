"""Builds the synthetic warehouse tables and writes them to DuckDB.

Usage:
    python -m src.data_gen.generate [--db data/warehouse.duckdb] [--seed 7]
"""
import argparse
import logging
from dataclasses import asdict
from datetime import date
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from . import stories
from .catalog import (
    BASE_RETURN_RATE,
    CATEGORY_REASONS,
    CHANNEL_RETURN_FACTOR,
    CHANNELS,
    COMMON_REASONS,
    DE_DTC_LAUNCH,
    PRODUCTS,
    REGION_SIZE,
)
from .weeks import PROMO_LIFT_PER_DISCOUNT, PROMOTIONS, promotion_discount, seasonality, week_starts

log = logging.getLogger(__name__)

DEFAULT_DB = Path("data/warehouse.duckdb")
NOISE_SIGMA = 0.15
LAUNCH_RAMP_WEEKS = 8
EVERYDAY_DEAL_CHANCE = 0.12
EVERYDAY_DEAL_PCT = 0.10
MEDIA_BUDGET = {"Search": 1.0, "Social": 0.8, "TV": 1.3, "Retail Media": 0.6}  # relative weekly spend
WEEKLY_MEDIA_BASE_USD = 60_000  # Search spend for one brand in the US in a normal week


def products_table() -> pd.DataFrame:
    rows = [{k: v for k, v in asdict(p).items() if k != "base_weekly_units"} for p in PRODUCTS]
    return pd.DataFrame(rows)


def channels_table() -> pd.DataFrame:
    return pd.DataFrame([{k: v for k, v in asdict(c).items() if k != "share"} for c in CHANNELS])


def promotions_table() -> pd.DataFrame:
    return pd.DataFrame([asdict(p) for p in PROMOTIONS])


def _channel_share(channel, week: date) -> float:
    if week < channel.launch_date:
        return 0.0
    if channel.channel_type == "DTC" and channel.region == "DE":
        return stories.dtc_ramp_share(channel.share, (week - channel.launch_date).days // 7)
    return channel.share


def _demand(product, channel, week: date, discount: float, growth: float, week_index: int) -> float:
    weeks_live = (week - product.launch_date).days // 7
    if weeks_live < 0:
        return 0.0
    ramp = min(1.0, (weeks_live + 1) / LAUNCH_RAMP_WEEKS)
    trend = (1 + growth) ** (week_index / 52)
    amazon_us_share = 0.38  # base_weekly_units is quoted for Amazon US
    share = _channel_share(channel, week) / amazon_us_share
    return (
        product.base_weekly_units
        * REGION_SIZE[channel.region]
        * share
        * ramp
        * trend
        * seasonality(week, product.category, product.subcategory)
        * (1 + PROMO_LIFT_PER_DISCOUNT * discount)
    )


def sales_and_inventory(rng: np.random.Generator) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Weekly sales per product, channel and region, and the matching stock positions."""
    growth = {p.sku: rng.uniform(-0.05, 0.25) for p in PRODUCTS}
    sales, stock = [], []
    for week_index, week in enumerate(week_starts()):
        for product in PRODUCTS:
            for channel in CHANNELS:
                promo = promotion_discount(week, channel.region, channel.channel, product.brand, product.category)
                deal = EVERYDAY_DEAL_PCT if rng.random() < EVERYDAY_DEAL_CHANCE else 0.0
                discount = max(promo, deal)
                demand = _demand(product, channel, week, discount, growth[product.sku], week_index)
                if demand <= 0:
                    continue
                demand_units = int(round(demand * rng.lognormal(0, NOISE_SIGMA)))
                stocked_out = stories.is_stockout(product.sku, channel.channel, channel.region, week)
                sellable = int(demand_units * stories.STOCKOUT_SELL_THROUGH) if stocked_out else demand_units
                cover = 0.1 if stocked_out else rng.uniform(3, 7)
                key = {"week_start": week, "sku": product.sku, "channel": channel.channel, "region": channel.region}
                gross = sellable * product.list_price
                sales.append({**key, "units_sold": sellable, "gross_sales": round(gross, 2),
                              "discount_amount": round(gross * discount, 2),
                              "net_sales": round(gross * (1 - discount), 2)})
                stock.append({**key, "on_hand_units": int(demand_units * cover), "is_stockout": stocked_out})
    return pd.DataFrame(sales), pd.DataFrame(stock)


def _reason_mix(category: str) -> dict[str, float]:
    mix = {**COMMON_REASONS, **CATEGORY_REASONS[category]}
    total = sum(mix.values())
    return {reason: share / total for reason, share in mix.items()}


def returns_table(sales: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Returned units per week, product, channel, region and reason (rows with zero returns left out)."""
    by_sku = {p.sku: p for p in PRODUCTS}
    channel_type = {(c.channel, c.region): c.channel_type for c in CHANNELS}
    product_quality = {p.sku: rng.uniform(0.8, 1.25) for p in PRODUCTS}
    rows = []
    for sale in sales.itertuples(index=False):
        product = by_sku[sale.sku]
        defect = stories.coating_factor(sale.sku, sale.week_start)
        rate = (BASE_RETURN_RATE[product.category] * CHANNEL_RETURN_FACTOR[channel_type[(sale.channel, sale.region)]]
                * product_quality[sale.sku] * (1.3 if product.subcategory == "Robot Vacuum" else 1.0) * defect)
        returned = int(rng.binomial(sale.units_sold, min(rate, 0.5)))
        if returned == 0:
            continue
        mix = _reason_mix(product.category)
        if defect > 1.0:
            others = {r: s * (1 - stories.COATING_REASON_SHARE) for r, s in mix.items() if r != stories.COATING_REASON}
            mix = {**others, stories.COATING_REASON: stories.COATING_REASON_SHARE}
        reasons = list(mix)
        counts = rng.multinomial(returned, [mix[r] for r in reasons])
        key = {"week_start": sale.week_start, "sku": sale.sku, "channel": sale.channel, "region": sale.region}
        rows.extend({**key, "reason": r, "units_returned": int(n)} for r, n in zip(reasons, counts) if n)
    return pd.DataFrame(rows)


def marketing_table(rng: np.random.Generator) -> pd.DataFrame:
    """Weekly media spend per region, brand and media type, in USD."""
    rows = []
    for week in week_starts():
        holiday = 1.8 if week.month in (11, 12) else 1.0
        for region, size in REGION_SIZE.items():
            for brand in ("Sharkie", "Ninjas"):
                for media, weight in MEDIA_BUDGET.items():
                    factor = holiday
                    if media == "Retail Media" and any(p.week_start == week and p.channel == "Amazon" for p in PROMOTIONS):
                        factor *= 2.5  # Prime Day
                    if region == "DE" and media == "Social" and week >= DE_DTC_LAUNCH:
                        factor *= 2.0  # supports the German DTC launch
                    spend = WEEKLY_MEDIA_BASE_USD * size * weight * factor * rng.lognormal(0, 0.1)
                    rows.append({"week_start": week, "region": region, "brand": brand, "media_type": media,
                                 "spend_usd": round(spend, 2)})
    return pd.DataFrame(rows)


def build_tables(seed: int) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)
    sales, inventory = sales_and_inventory(rng)
    return {
        "products": products_table(),
        "channels": channels_table(),
        "promotions": promotions_table(),
        "sales_weekly": sales,
        "inventory_weekly": inventory,
        "returns": returns_table(sales, rng),
        "marketing_spend": marketing_table(rng),
    }


def write_duckdb(tables: dict[str, pd.DataFrame], db_path: Path) -> None:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(db_path)) as con:
        con.execute("CREATE SCHEMA IF NOT EXISTS raw")
        for name, frame in tables.items():
            con.register("frame", frame)
            con.execute(f"CREATE OR REPLACE TABLE raw.{name} AS SELECT * FROM frame")
            con.unregister("frame")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--seed", type=int, default=7)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    tables = build_tables(args.seed)
    write_duckdb(tables, args.db)
    for name, frame in tables.items():
        log.info("raw.%-18s %8d rows", name, len(frame))


if __name__ == "__main__":
    main()
