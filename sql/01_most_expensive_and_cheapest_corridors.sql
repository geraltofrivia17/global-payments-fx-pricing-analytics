-- Which corridors had the highest and lowest average cost in the latest quarter?
-- is_rankable limits this to corridors whose surveyed amount is still worth about US$200, with at
-- least four providers and no sign of an official exchange rate that differs from the market.
set search_path = 'marts';

select
    case when rank() over most_expensive_first <= 10 then 'Most expensive' else 'Least expensive' end as list,
    least(rank() over most_expensive_first, rank() over cheapest_first) as position,
    c.corridor_name,
    round(f.avg_total_cost_pct, 2) as total_cost_pct,
    round(f.avg_fee_pct, 2) as fee_pct,
    round(f.avg_fx_margin_pct, 2) as fx_margin_pct,
    f.provider_count,
    f.service_count
from fct_corridor_summary as f
inner join dim_corridor as c using (corridor_key)
inner join dim_date as d using (period_key)
where d.is_headline_period and f.amount_usd = 200 and f.is_rankable
window
    most_expensive_first as (order by f.avg_total_cost_pct desc),
    cheapest_first as (order by f.avg_total_cost_pct)
qualify rank() over most_expensive_first <= 10 or rank() over cheapest_first <= 10
order by list desc, position;
