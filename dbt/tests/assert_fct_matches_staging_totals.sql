-- Total net sales and returns in the mart must match staging (no lost or duplicated rows).
with f as (
    select sum(net_sales_usd) as net, sum(units_returned) as ret from {{ ref('fct_product_weekly') }}
),
s as (
    select (select sum(net_sales_usd) from {{ ref('stg_sales') }})       as net,
           (select sum(units_returned) from {{ ref('stg_returns') }})    as ret
)
select * from f, s
where f.net <> s.net or f.ret <> s.ret
