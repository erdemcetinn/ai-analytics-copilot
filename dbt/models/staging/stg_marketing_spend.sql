-- Weekly marketing spend (USD).
select
    week_start,
    region,
    brand,
    media_type,
    cast(spend_usd as decimal(14, 2))      as spend_usd
from {{ source('raw', 'marketing_spend') }}
