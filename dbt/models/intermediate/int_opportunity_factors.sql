-- Grain: corridor. Evidence for opportunity scoring at US$200, over the latest observed quarters.
-- Uses provider-level costs so corridors with many surveyed routes are not over-weighted.
with summary as (
    select f.*, d.recency
    from {{ ref('fct_corridor_summary') }} as f
    inner join {{ ref('dim_date') }} as d using (period_key)
    where f.amount_usd = 200
),

-- Rounding to 9 decimals keeps equal corridors equal, so ranks do not depend on summation order
recent as (
    select
        corridor_key,
        count(*) as recent_quarters,
        round(avg(median_provider_cost_pct), 9) as cost_level_pct,
        round(avg(customer_gap_pts), 9) as customer_gap_pts,
        round(avg(best_three_cost_pct), 9) as best_three_cost_pct,
        round(avg(avg_total_cost_pct), 9) as avg_total_cost_pct,
        round(avg(provider_count), 9) as provider_count,
        avg(avg_fx_margin_pct) as fx_margin_pct,
        avg(avg_fee_pct) as fee_pct,
        avg(distorted_share) as distorted_share,
        avg(amount_real_usd) as amount_real_usd,
        bool_and(is_amount_comparable) as is_amount_comparable,
        sum(service_count) as service_observations
    from summary
    where recency <= {{ var('opportunity_window') }}
    group by corridor_key
),

persistence as (
    select
        corridor_key,
        count(*) as persistence_quarters,
        round(avg(cast(round(premium_to_corridor_median_pts, 9) > 0 as integer)), 9) as persistence_share
    from summary
    where recency <= {{ var('persistence_window') }}
    group by corridor_key
)

select
    r.*,
    p.persistence_quarters,
    p.persistence_share,
    c.sending_iso3,
    c.receiving_iso3,
    k.inflow_usd_million as receiving_inflow_usd_million,
    k.fatf_status,
    k.has_uk_sanctions_regime,
    case
        when k.fatf_status = 'Call for action' then 'Excluded: FATF call for action'
        when not r.is_amount_comparable then 'Excluded: surveyed amount no longer near US$200'
        when r.recent_quarters < {{ var('opportunity_window') }} then 'Excluded: missing recent quarters'
        when r.provider_count < {{ var('min_providers') }} then 'Excluded: too few providers observed'
        when r.distorted_share > 0.05 then 'Excluded: official rate differs from market rate'
        when k.inflow_usd_million is null then 'Excluded: no market size'
        else 'Eligible'
    end as eligibility
from recent as r
inner join persistence as p using (corridor_key)
inner join {{ ref('dim_corridor') }} as c using (corridor_key)
inner join {{ ref('dim_country') }} as k on c.receiving_iso3 = k.country_key
