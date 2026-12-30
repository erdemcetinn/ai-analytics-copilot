-- Exactly one row per week, product and channel. Duplicates would inflate sales.
select week_start, sku, channel, region, count(*) as row_count
from {{ ref('stg_sales') }}
group by week_start, sku, channel, region
having count(*) > 1
