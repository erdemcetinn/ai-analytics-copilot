-- Clean weekly sales. Money columns are USD DECIMAL (exact cents; DOUBLE is not exact).
select
    week_start,
    sku,
    channel,
    region,
    units_sold,
    cast(gross_sales as decimal(14, 2))      as gross_sales_usd,
    cast(discount_amount as decimal(14, 2))  as discount_usd,
    cast(net_sales as decimal(14, 2))        as net_sales_usd,
    -- Average selling price after discount. NULL when no units, to avoid division by zero.
    cast(net_sales / nullif(units_sold, 0) as decimal(14, 2)) as avg_selling_price_usd
from {{ source('raw', 'sales_weekly') }}
