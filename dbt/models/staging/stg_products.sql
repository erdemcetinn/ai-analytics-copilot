-- Product catalog. Price and cost in USD.
select
    sku,
    name                     as product_name,
    brand,
    category,
    subcategory,
    launch_date,
    cast(list_price as decimal(14, 2))     as list_price_usd,
    cast(unit_cost as decimal(14, 2))      as unit_cost_usd
from {{ source('raw', 'products') }}
