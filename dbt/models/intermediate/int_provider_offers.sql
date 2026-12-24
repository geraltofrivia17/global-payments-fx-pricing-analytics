-- Grain: quarter, corridor, amount and provider. Each provider counts once per market, through
-- its cheapest offer, so a provider surveyed on 12 payment routes weighs no more than one on 1.
-- Ranking happens twice: on the fee customers see, and on the total they pay.
with offers as (
    select
        q.period, q.corridor_id, q.sending_iso3, q.receiving_iso3, q.amount_usd, p.provider_key,
        count(*) as offer_count,
        min(q.total_cost_pct) as best_total_cost_pct,
        avg(q.total_cost_pct) as avg_total_cost_pct,
        -- Equally cheap offers can split cost differently; the lower fee is taken so rebuilds agree
        first(q.fee_pct order by q.total_cost_pct, q.fee_pct, q.service_id) as best_offer_fee_pct,
        first(q.fx_margin_pct order by q.total_cost_pct, q.fee_pct, q.service_id) as best_offer_fx_margin_pct,
        min(q.fee_pct) as lowest_fee_pct,
        bool_or(q.fx_status = 'Converted') as has_conversion
    from {{ ref('int_transfer_quotes') }} as q
    inner join {{ ref('int_providers') }} as p using (provider_name_source)
    where q.is_headline
    group by all
),

market as (
    select
        period, corridor_id, amount_usd,
        count(*) as provider_count,
        median(best_total_cost_pct) as market_median_cost_pct,
        min(best_total_cost_pct) as market_lowest_cost_pct
    from offers
    group by all
)

select
    o.*,
    m.provider_count,
    m.market_median_cost_pct,
    m.market_lowest_cost_pct,
    o.best_total_cost_pct - m.market_median_cost_pct as premium_to_median_pts,
    o.best_total_cost_pct - m.market_lowest_cost_pct as premium_to_lowest_pts,
    rank() over (
        partition by o.period, o.corridor_id, o.amount_usd order by o.lowest_fee_pct
    ) as rank_on_fee,
    rank() over (
        partition by o.period, o.corridor_id, o.amount_usd order by o.best_total_cost_pct
    ) as rank_on_total
from offers as o
inner join market as m using (period, corridor_id, amount_usd)
