-- One row per provider identity. A provider's type can differ by service, so type is held on the
-- fact; main_provider_type is its most common one and is for labelling only.
with services as (
    select p.provider_key, p.provider_name, t.provider_type, t.comparison_group, s.*
    from {{ ref('stg_rpw__services') }} as s
    inner join {{ ref('int_providers') }} as p using (provider_name_source)
    inner join {{ ref('provider_types') }} as t using (provider_type_source)
)

select
    s.provider_key,
    any_value(s.provider_name) as provider_name,
    mode(s.provider_type order by s.provider_type) as main_provider_type,
    mode(s.comparison_group order by s.comparison_group) as main_comparison_group,
    s.provider_key in (select d.provider_key from {{ ref('digital_only_mtos') }} as d) as is_digital_only_mto,
    min(s.period) as first_period,
    max(s.period) as last_period,
    count(distinct s.corridor_id) as corridors_ever,
    count(distinct s.corridor_id) filter (where s.period = '{{ var("headline_period") }}') as corridors_latest,
    count(distinct s.sending_iso3) filter (where s.period = '{{ var("headline_period") }}')
        as sending_countries_latest
from services as s
group by s.provider_key
