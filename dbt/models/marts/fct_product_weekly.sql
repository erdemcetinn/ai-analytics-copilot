-- Weekly product performance: sales, cost, margin, returns and stock in one table.
-- One row = one week, one product, one channel (channel + region).

with sales as (
    select * from {{ ref('stg_sales') }}
),

-- Returns have one row per reason. Aggregate to week, product and channel first.
returns as (
    select
        week_start, sku, channel, region,
        cast(sum(units_returned) as bigint) as units_returned
    from {{ ref('stg_returns') }}
    group by week_start, sku, channel, region
),

inventory as (
    select * from {{ ref('stg_inventory') }}
),

products as (
    select sku, unit_cost_usd from {{ ref('stg_products') }}
)

select
    s.week_start,
    s.sku,
    s.channel,
    s.region,

    -- Sales
    s.units_sold,
    s.gross_sales_usd,
    s.discount_usd,
    s.net_sales_usd,

    -- Cost and margin
    cast(s.units_sold * p.unit_cost_usd as decimal(14, 2))                    as cogs_usd,
    cast(s.net_sales_usd - s.units_sold * p.unit_cost_usd as decimal(14, 2))  as gross_margin_usd,

    -- Returns (0 when there were none that week)
    coalesce(r.units_returned, 0)                         as units_returned,

    -- Stock
    i.on_hand_units,
    coalesce(i.is_stockout, false)                        as is_stockout

from sales s
left join returns   r using (week_start, sku, channel, region)
left join inventory i using (week_start, sku, channel, region)
left join products  p using (sku)
