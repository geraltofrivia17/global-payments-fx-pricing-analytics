-- Grain: quarter and check. Every check counts affected rows out of the rows it was applied to.
with q as (select * from {{ ref('int_transfer_quotes') }}),

checks as (
    select period, 'Exchange rate not disclosed' as check_name, 'Completeness' as dimension,
        count(*) filter (where not is_rate_disclosed) as rows_flagged, count(*) as rows_tested from q group by period
    union all
    select period, 'Total cost missing', 'Completeness', count(*) filter (where is_total_missing), count(*) from q group by period
    union all
    select period, 'Fee + FX margin differs from published total', 'Financial reconciliation',
        count(*) filter (where is_cost_identity_broken), count(*) filter (where not is_total_missing) from q group by period
    union all
    select period, 'FX margin differs from quoted rates', 'Financial reconciliation',
        count(*) filter (where abs(fx_margin_recalculated_pct - fx_margin_pct) > {{ var('margin_recalc_tolerance') }}),
        count(*) filter (where fx_margin_recalculated_pct is not null and fx_margin_pct is not null) from q group by period
    union all
    select period, 'Surveyed amount no longer near US$200/500', 'Historical comparability',
        count(*) filter (where not is_amount_comparable), count(*) from q group by period
    union all
    select period, 'Official rate differs from market rate (margin below -5%)', 'Validity',
        count(*) filter (where is_rate_distorted), count(*) from q group by period
    union all
    select period, 'US$ amount stored with local currency code', 'Consistency',
        count(*) filter (where is_currency_label_suspect), count(*) from q group by period
    union all
    select period, 'Repeat of an identical offer', 'Uniqueness', count(*) filter (where is_repeat_offer), count(*) from q group by period
    union all
    select period, 'Collection date missing or unreadable', 'Timeliness', count(*) filter (where collected_on is null), count(*) from q group by period
)

select
    md5(period || '|' || check_name) as quality_key,
    period as period_key,
    check_name,
    dimension,
    rows_flagged,
    rows_tested,
    rows_flagged / nullif(rows_tested, 0) as flagged_share
from checks
