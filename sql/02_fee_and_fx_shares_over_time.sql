-- Has the fall in transfer cost come from fees or from exchange-rate margins?
-- First observed quarter of each year plus the latest, World Bank averaging basis.
set search_path = 'marts';

with yearly as (
    select
        d.period_label, d.period_index, t.avg_total_cost_pct, t.avg_fee_pct, t.avg_fx_margin_pct,
        row_number() over (partition by d.year order by d.period_index) as quarter_order,
        d.is_headline_period
    from fct_market_trends as t
    inner join dim_date as d using (period_key)
    where t.segment_type = 'Global' and t.amount_usd = 200
)

select
    period_label,
    round(avg_total_cost_pct, 2) as total_cost_pct,
    round(avg_fee_pct, 2) as fee_pct,
    round(avg_fx_margin_pct, 2) as fx_margin_pct,
    round(100 * avg_fx_margin_pct / avg_total_cost_pct, 1) as fx_share_of_cost_pct,
    round(avg_fee_pct - lag(avg_fee_pct) over (order by period_index), 2) as fee_change_pts,
    round(avg_fx_margin_pct - lag(avg_fx_margin_pct) over (order by period_index), 2) as fx_change_pts
from yearly
where quarter_order = 1 or is_headline_period
order by period_index;
