-- Joins must not fan out: exactly one row per week, product and channel.
select week_start, sku, channel, region, count(*) as row_count
from {{ ref('fct_product_weekly') }}
group by week_start, sku, channel, region
having count(*) > 1
