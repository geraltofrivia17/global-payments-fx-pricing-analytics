-- What does the same service charge on US$500 compared with US$200?
set search_path = 'marts';

select
    t.comparison_group as provider_type,
    count(*) as services,
    round(avg(a.total_cost_pct), 2) as cost_at_200_pct,
    round(avg(b.total_cost_pct), 2) as cost_at_500_pct,
    round(median(b.total_cost_pct - a.total_cost_pct), 2) as median_change_pts,
    round(avg(b.fee_pct - a.fee_pct), 2) as avg_fee_change_pts,
    round(avg(b.fx_margin_pct - a.fx_margin_pct), 2) as avg_fx_change_pts
from fct_transfer_pricing as a
inner join fct_transfer_pricing as b on a.service_id = b.service_id and b.amount_usd = 500
inner join dim_provider_type as t on a.provider_type_key = t.provider_type_key
inner join dim_date as d on a.period_key = d.period_key
where a.amount_usd = 200 and a.is_comparable and b.is_comparable and d.is_headline_period
group by grouping sets ((t.comparison_group), ())
order by services desc, 1;
