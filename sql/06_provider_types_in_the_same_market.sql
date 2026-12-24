-- How do banks and digital transfers compare with the alternative in the same corridor, quarter
-- and amount? Comparing inside each market removes differences in where providers operate.
set search_path = 'marts';

with cells as (
    select
        f.period_key, f.corridor_key, f.amount_usd,
        avg(f.total_cost_pct) filter (where t.comparison_group = 'Bank') as bank,
        avg(f.total_cost_pct) filter (where t.comparison_group = 'Money transfer operator') as mto,
        avg(f.total_cost_pct) filter (where s.digital_status = 'Digital') as digital,
        avg(f.total_cost_pct) filter (where s.digital_status = 'Not digital') as not_digital
    from fct_transfer_pricing as f
    inner join dim_provider_type as t using (provider_type_key)
    inner join dim_service as s using (service_key)
    inner join dim_date as d using (period_key)
    where f.is_comparable and d.recency <= 4
    group by all
),

pairs as (
    select 'Bank minus money transfer operator' as comparison, amount_usd, corridor_key, bank - mto as gap from cells
    union all
    select 'Digital minus not digital', amount_usd, corridor_key, digital - not_digital from cells
)

select
    comparison,
    amount_usd,
    count(gap) as market_quarters,
    count(distinct corridor_key) filter (where gap is not null) as corridors,
    round(avg(gap), 2) as avg_gap_pts,
    round(median(gap), 2) as median_gap_pts,
    round(100 * avg(cast(gap > 0 as integer)) filter (where gap is not null), 0) as pct_markets_first_group_more_expensive
from pairs
group by comparison, amount_usd
order by comparison, amount_usd;
