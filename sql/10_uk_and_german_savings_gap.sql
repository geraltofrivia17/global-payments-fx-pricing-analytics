-- For UK and German senders, where is the gap widest between a typical provider and the three
-- cheapest, and who are those three? Gaps are potential savings for a customer who switches.
set search_path = 'marts';

with offers as (
    select
        f.corridor_key, f.provider_count, f.best_total_cost_pct, f.market_median_cost_pct, p.provider_name,
        row_number() over (
            partition by f.corridor_key order by f.best_total_cost_pct, p.provider_name
        ) as position
    from fct_provider_performance as f
    inner join dim_provider as p using (provider_key)
    inner join dim_date as d using (period_key)
    where d.is_headline_period and f.amount_usd = 200 and f.provider_count >= 4
)

select
    c.corridor_name,
    any_value(o.provider_count) as providers,
    round(any_value(o.market_median_cost_pct), 2) as typical_provider_pct,
    round(avg(o.best_total_cost_pct), 2) as best_three_pct,
    round(any_value(o.market_median_cost_pct) - avg(o.best_total_cost_pct), 2) as gap_pts,
    round((any_value(o.market_median_cost_pct) - avg(o.best_total_cost_pct)) * 2, 2) as gap_usd_per_200,
    string_agg(o.provider_name, ', ' order by o.position) as three_cheapest
from offers as o
inner join dim_corridor as c using (corridor_key)
where o.position <= 3 and c.focus_market <> 'Other'
group by c.corridor_name
order by gap_pts desc, 1
limit 20;
