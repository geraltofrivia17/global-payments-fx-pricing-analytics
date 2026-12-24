with corridors as (
    select
        corridor_id, sending_iso3, receiving_iso3,
        min(period) as first_period, max(period) as last_period,
        count(distinct period) as observed_quarters
    from {{ ref('stg_rpw__services') }}
    group by all
)

select
    c.corridor_id as corridor_key,
    c.sending_iso3,
    c.receiving_iso3,
    s.country_name || ' to ' || r.country_name as corridor_name,
    s.country_name as sending_country,
    r.country_name as receiving_country,
    s.region_short as sending_region,
    r.region_short as receiving_region,
    case c.sending_iso3 when 'GBR' then 'United Kingdom' when 'DEU' then 'Germany' else 'Other' end
        as focus_market,
    c.first_period,
    c.last_period,
    c.observed_quarters,
    c.last_period = '{{ var("headline_period") }}' as is_active
from corridors as c
inner join {{ ref('dim_country') }} as s on c.sending_iso3 = s.country_key
inner join {{ ref('dim_country') }} as r on c.receiving_iso3 = r.country_key
