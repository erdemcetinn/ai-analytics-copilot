-- Net sales can never be negative. The test fails if this query returns any rows.
select *
from {{ ref('stg_sales') }}
where net_sales_usd < 0
