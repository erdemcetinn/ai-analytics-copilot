-- Net sales must equal gross sales minus discount. 1 cent tolerance: the source rounds each figure separately.
select *
from {{ ref('stg_sales') }}
where abs(net_sales_usd - (gross_sales_usd - discount_usd)) > 0.01
