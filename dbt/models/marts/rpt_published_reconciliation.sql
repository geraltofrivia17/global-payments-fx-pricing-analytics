-- Grain: one figure published in a World Bank RPW report. Rebuilds each from source rows.
-- Differences are reported, not hidden: anything not equal to two decimals shows as "Differs".
with q as (
    select i.*, t.counts_as_bank, t.counts_as_mto, t.counts_as_post, t.provider_type, p.provider_key
    from {{ ref('int_transfer_quotes') }} as i
    inner join {{ ref('provider_types') }} as t using (provider_type_source)
    inner join {{ ref('int_providers') }} as p using (provider_name_source)
    where i.is_headline and i.period in (select b.period from {{ ref('published_benchmarks') }} as b)
),

rebuilt as (
    select period, amount_usd, 'global_average' as metric, 'Global' as segment, avg(total_cost_pct) as pct, count(*) as n
    from q group by all
    union all
    select period, amount_usd, 'receiving_region', receiving_region_published, avg(total_cost_pct), count(*) from q group by all
    union all
    select period, amount_usd, 'sending_country', sending_iso3, avg(total_cost_pct), count(*) from q group by all
    union all
    select period, amount_usd, 'receiving_country', receiving_iso3, avg(total_cost_pct), count(*) from q group by all
    union all
    -- Hybrid firms ("Bank / Money Transfer Operator") count in both published groups
    select period, amount_usd, 'provider_type', 'Bank', avg(total_cost_pct), count(*) from q where counts_as_bank group by all
    union all
    select period, amount_usd, 'provider_type', 'MTO', avg(total_cost_pct), count(*) from q where counts_as_mto group by all
    union all
    select period, amount_usd, 'provider_type', 'Post office', avg(total_cost_pct), count(*) from q where counts_as_post group by all
    union all
    select period, amount_usd, 'provider_type', 'Mobile operator', avg(total_cost_pct), count(*) from q
    where provider_type = 'Mobile operator' group by all
    union all
    select period, amount_usd, 'digital', case when is_digital then 'Digital' else 'Not digital' end, avg(total_cost_pct), count(*)
    from q group by all
    union all
    select period, amount_usd, 'payment_instrument', {{ payment_group() }}, avg(total_cost_pct), count(*) from q group by all
    union all
    select period, amount_usd, 'international_mto_index', 'Western Union and MoneyGram', avg(total_cost_pct), count(*)
    from q where provider_key in ('westernunion', 'moneygram') group by all
)

select
    b.benchmark_id, b.report_issue, b.period as period_key, b.amount_usd, b.metric, b.segment,
    b.published_pct,
    r.pct as rebuilt_pct,
    r.n as service_count,
    round(r.pct, 2) - b.published_pct as difference_pts,
    case when abs(round(r.pct, 2) - b.published_pct) < 0.005 then 'Matches' else 'Differs' end as status
from {{ ref('published_benchmarks') }} as b
left join rebuilt as r
    on b.period = r.period and b.amount_usd = r.amount_usd and b.metric = r.metric and b.segment = r.segment
