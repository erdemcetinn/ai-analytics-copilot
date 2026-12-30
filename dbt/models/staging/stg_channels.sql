-- Sales channels. A channel is identified by (channel, region).
select
    channel,
    region,
    channel_type,
    launch_date              as channel_launch_date
from {{ source('raw', 'channels') }}
