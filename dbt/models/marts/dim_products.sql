-- Product dimension: product attributes and unit margin.
select
    sku,
    product_name,
    brand,
    category,
    subcategory,
    launch_date,
    list_price_usd,
    unit_cost_usd,
    cast(list_price_usd - unit_cost_usd as decimal(14, 2)) as list_unit_margin_usd
from {{ ref('stg_products') }}
