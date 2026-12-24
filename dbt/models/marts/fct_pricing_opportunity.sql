-- Grain: eligible corridor and strategy scenario. Weights are hypothetical (seed scoring_weights).
-- Each component is a percentile rank from 0 to 100 across eligible corridors, higher = stronger case.
with eligible as (
    select * from {{ ref('int_opportunity_factors') }} where eligibility = 'Eligible'
),

scored as (
    select
        *,
        100 * percent_rank() over (order by cost_level_pct) as cost_level,
        100 * percent_rank() over (order by persistence_share) as persistence,
        100 * percent_rank() over (order by customer_gap_pts) as customer_gap,
        100 * percent_rank() over (order by provider_count desc) as low_competition,
        100 * percent_rank() over (order by receiving_inflow_usd_million) as market_size
    from eligible
),

components as (
    unpivot (
        select corridor_key, cost_level, persistence, customer_gap, low_competition, market_size from scored
    ) on cost_level, persistence, customer_gap, low_competition, market_size
    into name component value component_score
),

totals as (
    select c.corridor_key, w.scenario, sum(w.weight * c.component_score) as opportunity_score
    from components as c
    inner join {{ ref('scoring_weights') }} as w using (component)
    group by all
)

select
    md5(t.corridor_key || '|' || t.scenario) as opportunity_key,
    t.corridor_key,
    t.scenario,
    t.opportunity_score,
    rank() over (partition by t.scenario order by t.opportunity_score desc) as scenario_rank,
    s.cost_level as score_cost_level,
    s.persistence as score_persistence,
    s.customer_gap as score_customer_gap,
    s.low_competition as score_low_competition,
    s.market_size as score_market_size,
    s.cost_level_pct,
    s.avg_total_cost_pct,
    s.best_three_cost_pct,
    s.customer_gap_pts,
    s.provider_count,
    s.persistence_share,
    s.fx_margin_pct,
    s.receiving_inflow_usd_million,
    s.service_observations,
    s.fatf_status,
    s.has_uk_sanctions_regime,
    case
        when s.fatf_status <> 'Not listed' or s.has_uk_sanctions_regime then 'Compliance review first'
        else 'Standard review'
    end as compliance_route
from totals as t
inner join scored as s using (corridor_key)
