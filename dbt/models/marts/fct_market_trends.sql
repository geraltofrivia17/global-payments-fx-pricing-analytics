-- Grain: quarter, amount, segment type and segment. Simple averages across services, the World
-- Bank's headline basis. Provider groups are exclusive here. See docs/methodology.md.
with base as (
    select
        q.period, q.amount_usd, q.total_cost_pct, q.fee_pct, q.fx_margin_pct, q.fx_status, q.corridor_id,
        q.is_amount_comparable, c.receiving_region, c.sending_country, t.comparison_group,
        case when q.is_digital then 'Digital' when not q.is_digital then 'Not digital' end as digital_status
    from {{ ref('int_transfer_quotes') }} as q
    inner join {{ ref('dim_corridor') }} as c on q.corridor_id = c.corridor_key
    inner join {{ ref('provider_types') }} as t using (provider_type_source)
    where q.is_headline
),

segmented as (
    select
        period, amount_usd,
        case grouping_id(receiving_region, sending_country, comparison_group, digital_status)
            when 7 then 'Receiving region' when 11 then 'Sending country'
            when 13 then 'Provider type' when 14 then 'Digital' else 'Global'
        end as segment_type,
        coalesce(receiving_region, sending_country, comparison_group, digital_status, 'Global') as segment,
        count(*) as service_count,
        count(distinct corridor_id) as corridor_count,
        avg(total_cost_pct) as avg_total_cost_pct,
        median(total_cost_pct) as median_total_cost_pct,
        avg(fee_pct) as avg_fee_pct,
        avg(fx_margin_pct) as avg_fx_margin_pct,
        avg(total_cost_pct) filter (where is_amount_comparable) as avg_comparable_cost_pct
    from base
    group by grouping sets (
        (period, amount_usd),
        (period, amount_usd, receiving_region),
        (period, amount_usd, sending_country),
        (period, amount_usd, comparison_group),
        (period, amount_usd, digital_status)
    )
    having not (grouping(digital_status) = 0 and digital_status is null)
)

select
    md5(concat_ws('|', s.period, s.amount_usd, s.segment_type, s.segment)) as trend_key,
    s.period as period_key,
    s.* exclude (period),
    s.avg_total_cost_pct - lag(s.avg_total_cost_pct) over history as change_pts,
    s.avg_total_cost_pct - first_value(s.avg_total_cost_pct) over history as change_since_start_pts,
    avg(s.avg_total_cost_pct) over (history rows between 3 preceding and current row) as moving_avg_4_pct,
    s.avg_total_cost_pct - {{ var('sdg_target_pct') }} as gap_to_sdg_target_pts
from segmented as s
inner join {{ ref('dim_date') }} as d on s.period = d.period_key
window history as (partition by s.amount_usd, s.segment_type, s.segment order by d.period_index)
