-- Weekly returns by reason.
select
    week_start,
    sku,
    channel,
    region,
    reason                   as return_reason,
    units_returned
from {{ source('raw', 'returns') }}
