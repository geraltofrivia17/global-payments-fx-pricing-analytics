-- One row per provider name as written in the source, mapped to a single provider identity.
-- Names that differ only by case, accents, spacing or punctuation merge automatically;
-- rebrands and misspellings merge through the reviewed provider_aliases seed.
with names as (
    select
        provider_name_source,
        {{ squash_name('provider_name_source') }} as provider_key_source,
        count(*) as service_count,
        max(period) as last_period
    from {{ ref('stg_rpw__services') }}
    group by all
),

keyed as (
    select n.*, coalesce(a.provider_key, n.provider_key_source) as provider_key
    from names as n
    left join {{ ref('provider_aliases') }} as a using (provider_key_source)
)

select
    *,
    -- Display name: the spelling used most in the latest quarter the provider was surveyed
    first_value(provider_name_source) over (
        partition by provider_key
        order by last_period desc, service_count desc, provider_name_source
    ) as provider_name
from keyed
