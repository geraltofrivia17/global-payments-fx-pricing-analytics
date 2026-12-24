-- Grain: one surveyed service at one transfer amount. Row count is exactly twice the source.
select
    q.quote_key,
    q.service_id,
    q.period as period_key,
    q.corridor_id as corridor_key,
    q.sending_iso3,
    q.receiving_iso3,
    p.provider_key,
    md5(t.provider_type) as provider_type_key,
    {{ surrogate_key([payment_group(), access_group(), receiving_group(), 'speed', 'is_digital']) }} as service_key,
    q.amount_usd,
    q.sending_currency,
    q.amount_lcu,
    q.fee_lcu,
    q.applied_rate,
    q.interbank_rate,
    q.fx_status,
    q.fee_pct,
    q.fx_margin_pct,
    q.total_cost_pct,
    q.amount_real_usd,
    -- Cost in money terms on the nominal survey amount, comparable across currencies
    q.total_cost_pct / 100 * q.amount_usd as total_cost_usd,
    q.is_headline,
    q.is_amount_comparable,
    q.is_real_200,
    q.is_headline and q.is_amount_comparable and not q.is_rate_distorted and not q.is_cost_identity_broken
        as is_comparable,
    q.is_rate_distorted,
    q.is_cost_identity_broken,
    q.is_currency_label_suspect,
    q.is_repeat_offer,
    coalesce(q.exclusion_reason, 'Included') as headline_status,
    q.collected_on
from {{ ref('int_transfer_quotes') }} as q
inner join {{ ref('int_providers') }} as p using (provider_name_source)
inner join {{ ref('provider_types') }} as t using (provider_type_source)
