-- Grain: quarter, corridor, amount. Headline population (disclosed rates, not sent from Russia).
with service_level as (
    select
        period, corridor_id, amount_usd,
        count(*) as service_count,
        avg(total_cost_pct) as avg_total_cost_pct,
        median(total_cost_pct) as median_total_cost_pct,
        min(total_cost_pct) as min_total_cost_pct,
        max(total_cost_pct) as max_total_cost_pct,
        stddev_samp(total_cost_pct) as stddev_total_cost_pts,
        quantile_cont(total_cost_pct, 0.75) - quantile_cont(total_cost_pct, 0.25) as iqr_total_cost_pts,
        avg(fee_pct) as avg_fee_pct,
        avg(fx_margin_pct) as avg_fx_margin_pct,
        avg(cast(fx_status = 'Converted' as integer)) as converted_share,
        avg(cast(is_rate_distorted as integer)) as distorted_share,
        bool_and(is_amount_comparable) as is_amount_comparable,
        avg(amount_real_usd) as amount_real_usd
    from {{ ref('int_transfer_quotes') }}
    where is_headline
    group by all
),

provider_level as (
    select
        period, corridor_id, amount_usd,
        any_value(provider_count) as provider_count,
        any_value(market_median_cost_pct) as median_provider_cost_pct,
        -- Average of the three cheapest providers: what an informed customer could pay.
        -- Same idea as the World Bank's SmaRT target, without its access and speed conditions.
        avg(best_total_cost_pct) filter (where cheapest_order <= 3) as best_three_cost_pct
    from (
        select *, row_number() over (
            partition by period, corridor_id, amount_usd order by best_total_cost_pct, provider_key
        ) as cheapest_order
        from {{ ref('int_provider_offers') }}
    )
    group by all
),

quarter_level as (
    select period, amount_usd, median(avg_total_cost_pct) as all_corridor_median_pct
    from service_level
    group by all
)

select
    md5(concat_ws('|', s.period, s.corridor_id, s.amount_usd)) as corridor_summary_key,
    s.period as period_key,
    s.corridor_id as corridor_key,
    s.* exclude (period, corridor_id),
    p.provider_count,
    -- Fit for ranking against other corridors: amount near its nominal value, at least four
    -- providers, and no sign that the official exchange rate differs from the market rate.
    -- Providers cannot sell below the market on average, so an average margin under -1% is one.
    s.is_amount_comparable and p.provider_count >= {{ var('min_providers') }}
        and s.distorted_share <= 0.05 and s.avg_fx_margin_pct >= -1 as is_rankable,
    p.median_provider_cost_pct,
    p.best_three_cost_pct,
    p.median_provider_cost_pct - p.best_three_cost_pct as customer_gap_pts,
    q.all_corridor_median_pct,
    s.avg_total_cost_pct - q.all_corridor_median_pct as premium_to_corridor_median_pts,
    s.avg_total_cost_pct - lag(s.avg_total_cost_pct) over history as change_pts,
    avg(s.avg_total_cost_pct) over (history rows between 3 preceding and current row) as moving_avg_4_pct,
    dense_rank() over (partition by s.period, s.amount_usd order by round(s.avg_total_cost_pct, 9) desc) as rank_most_expensive,
    -- The corridor breaks ties, so a rebuild always gives the same quartiles
    ntile(4) over (partition by s.period, s.amount_usd order by round(s.avg_total_cost_pct, 9), s.corridor_id) as cost_quartile
from service_level as s
inner join provider_level as p using (period, corridor_id, amount_usd)
inner join quarter_level as q using (period, amount_usd)
inner join {{ ref('dim_date') }} as d on s.period = d.period_key
window history as (partition by s.corridor_id, s.amount_usd order by d.period_index)
