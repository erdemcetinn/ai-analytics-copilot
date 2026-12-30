-- Channel dimension. A channel = channel + region (Amazon US and Amazon UK are separate).
select
    channel,
    region,
    channel_type,
    channel_launch_date,
    channel_type = 'DTC' as is_direct_to_consumer
from {{ ref('stg_channels') }}
