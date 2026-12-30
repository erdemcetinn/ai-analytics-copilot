-- Weekly stock position.
select
    week_start,
    sku,
    channel,
    region,
    on_hand_units,
    is_stockout
from {{ source('raw', 'inventory_weekly') }}
