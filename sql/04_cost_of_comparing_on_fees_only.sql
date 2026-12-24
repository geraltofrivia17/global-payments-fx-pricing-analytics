-- Compare providers within each corridor. One result per transfer amount.
-- Each provider competes on its lowest fee and its best available total cost.
set search_path = 'marts';

with market as (
    select
        period_key, corridor_key, amount_usd,
        -- Ties on the fee go to the better total, which favours the fee-only shopper
        first(best_total_cost_pct order by round(lowest_fee_pct, 9), best_total_cost_pct) as fee_winner_total_pct,
        min(best_total_cost_pct) as lowest_total_pct,
        count(*) as providers
    from fct_provider_performance
    inner join dim_date using (period_key)
    where is_headline_period
    group by all
    having count(*) >= 4
)

select
    amount_usd,
    count(*) as markets,
    count(*) filter (where fee_winner_total_pct > lowest_total_pct + 0.005) as affected,
    round(100 * avg(cast(fee_winner_total_pct > lowest_total_pct + 0.005 as integer)), 1) as pct_markets_fee_misleads,
    round(avg(fee_winner_total_pct - lowest_total_pct), 2) as avg_extra_cost_pts,
    round(median(fee_winner_total_pct - lowest_total_pct), 2) as median_extra_cost_pts,
    round(avg(fee_winner_total_pct - lowest_total_pct) * amount_usd / 100, 2) as avg_extra_cost_usd
from market
group by amount_usd
order by amount_usd;
