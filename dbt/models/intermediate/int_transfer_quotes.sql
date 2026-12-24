-- Grain: one row per surveyed service and transfer amount (US$200 and US$500 equivalents).
-- Recomputes the fee percentage and FX margin from source rates and sets every quality flag.
-- Rows are never dropped here: exclusions are flags, so counts always tie back to the source.
with amounts as (
    select * exclude (
        amount_lcu_200, fee_lcu_200, applied_rate_200, fx_margin_pct_200, total_cost_pct_200,
        amount_lcu_500, fee_lcu_500, applied_rate_500, fx_margin_pct_500, total_cost_pct_500
    ),
    200 as amount_usd, amount_lcu_200 as amount_lcu, fee_lcu_200 as fee_lcu,
    applied_rate_200 as applied_rate, fx_margin_pct_200 as fx_margin_pct,
    total_cost_pct_200 as total_cost_pct
    from {{ ref('stg_rpw__services') }}
    union all
    select * exclude (
        amount_lcu_200, fee_lcu_200, applied_rate_200, fx_margin_pct_200, total_cost_pct_200,
        amount_lcu_500, fee_lcu_500, applied_rate_500, fx_margin_pct_500, total_cost_pct_500
    ),
    500, amount_lcu_500, fee_lcu_500, applied_rate_500, fx_margin_pct_500, total_cost_pct_500
    from {{ ref('stg_rpw__services') }}
),

official_rate as (
    -- Official rate for the survey year, or the latest earlier year when not yet published
    select q.sending_iso3, q.year, arg_max(x.lcu_per_usd, x.year) as lcu_per_usd
    from (select distinct sending_iso3, year from amounts) as q
    inner join {{ ref('stg_wdi__exchange_rates') }} as x
        on q.sending_iso3 = x.iso3 and q.year >= x.year
    group by all
),

measured as (
    select
        a.*,
        r.lcu_per_usd,
        case when a.amount_lcu > 0 then 100.0 * a.fee_lcu / a.amount_lcu end as fee_pct,
        -- A rate of exactly 1 on both sides of a disclosed quote means the payout is in the
        -- sending currency, so no conversion was priced.
        case
            when not a.is_rate_disclosed then 'Not disclosed'
            when a.applied_rate = 1 and a.interbank_rate = 1 then 'No conversion'
            else 'Converted'
        end as fx_status,
        case
            when a.is_rate_disclosed and a.interbank_rate > 0 and a.applied_rate > 0
                then 100.0 * (a.interbank_rate - a.applied_rate) / a.interbank_rate
        end as fx_margin_recalculated_pct,
        -- Exactly 200 or 500 in a currency worth far less than a dollar is a US$ amount
        -- stored with the local currency code (for example "200 CRC"). An amount labelled USD is correct.
        coalesce(a.amount_lcu = a.amount_usd and a.sending_currency <> 'USD' and r.lcu_per_usd > 1.6, false)
            as is_currency_label_suspect
    from amounts as a
    left join official_rate as r
        on a.sending_iso3 = r.sending_iso3 and a.year = r.year
),

flagged as (
    select
        *,
        fee_pct + fx_margin_pct as total_cost_recalculated_pct,
        case
            when is_currency_label_suspect or sending_currency = 'USD' then amount_lcu
            else amount_lcu / lcu_per_usd
        end as amount_real_usd,
        total_cost_pct is null as is_total_missing,
        coalesce(abs(fee_pct + fx_margin_pct - total_cost_pct) > {{ var('cost_identity_tolerance') }}, false)
            as is_cost_identity_broken,
        coalesce(fx_margin_pct < {{ var('distorted_margin_floor') }}, false) as is_rate_distorted
    from measured
)

select
    md5(service_id || '|' || amount_usd) as quote_key,
    *,
    coalesce(
        abs(amount_real_usd / amount_usd - 1) <= {{ var('amount_band') }}, false
    ) as is_amount_comparable,
    -- Inflation and devaluation have moved some surveyed amounts: South Africa's "US$500" is now
    -- worth about US$190. This marks whichever tier is really worth about US$200 today.
    coalesce(abs(amount_real_usd / 200 - 1) <= {{ var('amount_band') }}, false) as is_real_200,
    case
        when is_total_missing then 'Total cost missing'
        when not is_rate_disclosed then 'Exchange rate not disclosed'
        when sending_iso3 = 'RUS' then 'Sent from Russia'
    end as exclusion_reason,
    -- The World Bank's own basis: disclosed rates, excluding services sent from Russia
    (not is_total_missing and is_rate_disclosed and sending_iso3 <> 'RUS') as is_headline,
    -- Digital transfer as the World Bank defines it: started online or self-assisted, paid
    -- without cash, received into an account. Not derivable before 2016 Q2.
    case when source_sheet = 'from_2016q2' then
        access_point_source in ('Internet', 'Mobile phone')
        and payment_instrument_source <> 'Cash'
        and coalesce(pickup_method_source, '') <> 'Cash'
    end as is_digital,
    row_number() over (
        partition by period, corridor_id, provider_name_source, provider_type_source, legacy_product,
            payment_instrument_source, access_point_source, pickup_method_source, speed, amount_usd,
            fee_lcu, fx_margin_pct, total_cost_pct
        order by service_id
    ) > 1 as is_repeat_offer
from flagged
