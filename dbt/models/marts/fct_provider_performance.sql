-- Grain: quarter, corridor, amount, provider. Ranks compare providers inside one market only.
select
    md5(concat_ws('|', o.period, o.corridor_id, o.amount_usd, o.provider_key)) as performance_key,
    o.period as period_key,
    o.corridor_id as corridor_key,
    o.provider_key,
    o.amount_usd,
    o.offer_count,
    o.provider_count,
    o.best_total_cost_pct,
    o.avg_total_cost_pct,
    o.best_offer_fee_pct,
    o.best_offer_fx_margin_pct,
    o.lowest_fee_pct,
    o.market_median_cost_pct,
    o.market_lowest_cost_pct,
    o.premium_to_median_pts,
    o.premium_to_lowest_pts,
    o.rank_on_fee,
    o.rank_on_total,
    cast(o.rank_on_total as integer) - cast(o.rank_on_fee as integer) as places_lost_after_fx,
    o.rank_on_total = 1 as is_cheapest,
    o.rank_on_total <= 3 as is_top_three,
    o.has_conversion,
    -- Change since the provider was last observed in this market
    o.best_total_cost_pct - lag(o.best_total_cost_pct) over provider_history as change_pts,
    cast(o.rank_on_total as integer) - cast(lag(o.rank_on_total) over provider_history as integer) as rank_change,
    stddev_samp(o.best_total_cost_pct) over (
        partition by o.corridor_id, o.amount_usd, o.provider_key
        order by d.period_index rows between 7 preceding and current row
    ) as rolling_8_stddev_pts
from {{ ref('int_provider_offers') }} as o
inner join {{ ref('dim_date') }} as d on o.period = d.period_key
window provider_history as (
    partition by o.corridor_id, o.amount_usd, o.provider_key order by d.period_index
)
