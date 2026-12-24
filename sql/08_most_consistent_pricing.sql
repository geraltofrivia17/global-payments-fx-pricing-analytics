-- Which providers change their price least within a market? The middle market's rolling
-- 8-observation standard deviation, for providers active in the latest quarter with at least 20 markets.
set search_path = 'marts';

with stability as (
    select
        p.provider_name,
        p.main_comparison_group as provider_type,
        count(*) as markets,
        median(f.rolling_8_stddev_pts) as volatility_pts,
        avg(f.best_total_cost_pct) as avg_cost_pct,
        median(f.premium_to_median_pts) as premium_to_median_pts
    from fct_provider_performance as f
    inner join dim_provider as p using (provider_key)
    inner join dim_date as d using (period_key)
    where d.is_headline_period and f.amount_usd = 200 and f.rolling_8_stddev_pts is not null
    group by all
    having count(*) >= 20
)

select
    provider_name,
    provider_type,
    markets,
    round(volatility_pts, 2) as volatility_pts,
    round(avg_cost_pct, 2) as avg_cost_pct,
    round(premium_to_median_pts, 2) as premium_to_median_pts,
    ntile(3) over (order by volatility_pts) as stability_third
from stability
order by volatility_pts;
