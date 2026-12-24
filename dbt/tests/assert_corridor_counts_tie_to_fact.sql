-- Guards against double-counting: corridor totals must add back to headline rows.
with fact as (
    select period_key, amount_usd, count(*) as n from {{ ref('fct_transfer_pricing') }} where is_headline group by all
),
summary as (
    select period_key, amount_usd, sum(service_count) as n from {{ ref('fct_corridor_summary') }} group by all
)
select * from fact full join summary using (period_key, amount_usd) where fact.n is distinct from summary.n
