-- One row per country that sends or receives in the survey. Plays two roles: sending and receiving.
with used as (
    select distinct sending_iso3 as iso3 from {{ ref('stg_rpw__services') }}
    union
    select distinct receiving_iso3 from {{ ref('stg_rpw__services') }}
),

inflows as (
    select
        coalesce(a.iso3, c.iso3) as iso3,
        arg_max(f.usd_million, f.year) as inflow_usd_million,
        max(f.year) as inflow_year
    from {{ ref('stg_wb__remittance_inflows') }} as f
    left join {{ ref('flow_country_aliases') }} as a on f.country_name = a.country_name
    left join {{ ref('stg_rpw__countries') }} as c on f.country_name = c.country_name and c.iso3 <> 'ZAR'
    -- Some countries stopped reporting years ago (Eritrea's last figure is from 2000)
    where f.year >= 2022
    group by 1
)

select
    u.iso3 as country_key,
    case u.iso3
        when 'ANT' then 'Netherlands Antilles'
        when 'GBR' then 'United Kingdom'
        -- Everyday short names, so tables and charts need no cut-off labels. The ISO code is the key
        when 'COD' then 'DR Congo'
        when 'EGY' then 'Egypt'
        when 'GMB' then 'Gambia'
        when 'KGZ' then 'Kyrgyzstan'
        when 'KOR' then 'South Korea'
        when 'RUS' then 'Russia'
        when 'SYR' then 'Syria'
        when 'YEM' then 'Yemen'
        else coalesce(c.country_name, u.iso3)
    end as country_name,
    coalesce(c.region, s.region) as region,
    case coalesce(c.region, s.region)
        when 'Middle East, North Africa, Afghanistan & Pakistan' then 'MENA, Afghanistan & Pakistan'
        else coalesce(c.region, s.region)
    end as region_short,
    coalesce(c.income_group, 'Not classified') as income_group,
    c.g20_membership is not null as is_g20,
    coalesce(j.fatf_status, 'Not listed') as fatf_status,
    coalesce(j.uk_sanctions_regime, false) as has_uk_sanctions_regime,
    i.inflow_usd_million,
    i.inflow_year
from used as u
left join {{ ref('stg_rpw__countries') }} as c using (iso3)
left join {{ ref('region_supplement') }} as s using (iso3)
left join {{ ref('jurisdiction_screen') }} as j using (iso3)
left join inflows as i using (iso3)
