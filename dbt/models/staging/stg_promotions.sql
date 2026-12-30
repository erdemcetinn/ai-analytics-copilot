-- Promotions. "All" means the promotion applies to every value of that field.
select
    promo_id,
    name                     as promo_name,
    week_start,
    region,
    channel,
    brand,
    category,
    discount_pct
from {{ source('raw', 'promotions') }}
