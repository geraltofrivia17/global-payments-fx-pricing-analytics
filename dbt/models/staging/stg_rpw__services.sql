-- One row per surveyed service. The source splits at 2016 Q2, when the World Bank replaced
-- "product" with separate payment instrument and receiving method fields.
with from_2016q2 as (
    select
        id, period, source_code, source_region, "source_G8G20" as source_g20,
        destination_code, destination_region, "destination_G8G20" as destination_g20, corridor,
        firm, firm_type, null as legacy_product,
        "payment instrument" as payment_instrument,
        "access point" as access_point,
        "pickup method" as pickup_method,
        "receiving network coverage" as receiving_coverage,
        "speed actual" as speed,
        "cc1 lcu code" as lcu_code,
        "cc1 lcu amount", "cc1 lcu fee", "cc1 lcu fx rate", "cc1 fx margin", "cc1 total cost %",
        "cc2 lcu amount", "cc2 lcu fee", "cc2 lcu fx rate", "cc2 fx margin", "cc2 total cost %",
        "inter lcu bank fx", transparent, "date",
        'from_2016q2' as source_sheet
    from {{ source('raw', 'rpw_from_2016q2') }}
),

to_2016q1 as (
    select
        id, period, source_code, source_region, "source_G8G20",
        destination_code, destination_region, "destination_G8G20", corridor,
        firm, firm_type, product,
        null,
        "sending location",
        "pick-up method",
        coverage,
        "speed actual",
        "cc1 lcu code",
        "cc1 lcu amount", "cc1 lcu fee", "cc1 lcu fx rate", "cc1 fx margin", "cc1 total cost %",
        "cc2 lcu amount", "cc2 lcu fee", "cc2 lcu fx rate", "cc2 fx margin", "cc2 total cost %",
        "inter lcu bank fx", transparent, "date",
        'to_2016q1'
    from {{ source('raw', 'rpw_to_2016q1') }}
),

combined as (
    select * from from_2016q2
    union all
    select * from to_2016q1
)

select
    -- Five ids are reused for different services in 2014 Q4 and 2015 Q1, so id alone is not a key.
    period || '-' || cast(cast(cast(id as double) as bigint) as varchar) as service_id,
    period,
    cast(left(period, 4) as integer) as year,
    cast(substr(period, 6, 1) as integer) as quarter,
    upper(trim(source_code)) as sending_iso3,
    upper(trim(destination_code)) as receiving_iso3,
    upper(trim(source_code)) || '-' || upper(trim(destination_code)) as corridor_id,
    trim(source_g20) <> '..' as sending_is_g20,
    trim(destination_g20) <> '..' as receiving_is_g20,
    -- Region as labelled in that quarter's release. Needed to reproduce published regional tables.
    nullif(trim(destination_region), '..') as receiving_region_published,
    trim(firm) as provider_name_source,
    lower(regexp_replace(trim(firm_type), '\s*/\s*', ' / ', 'g')) as provider_type_source,
    nullif(trim(legacy_product), '') as legacy_product,
    nullif(trim(payment_instrument), '') as payment_instrument_source,
    nullif(nullif(trim(access_point), ''), 'Not available') as access_point_source,
    nullif(trim(pickup_method), '') as pickup_method_source,
    nullif(trim(receiving_coverage), '') as receiving_coverage,
    case lower(trim(speed))
        when 'less than one hour' then 'Less than one hour'
        when 'same day' then 'Same day'
        when 'next day' then 'Next day'
        when '2 days' then '2 days'
        when '1-3 days' then '2 days'
        when '3-5 days' then '3-5 days'
        when '6 days or more' then '6 days or more'
        else 'Not stated'
    end as speed,
    case upper(trim(lcu_code)) when 'CFA' then 'XOF/XAF' when 'XOF' then 'XOF/XAF'
        when 'XAF' then 'XOF/XAF' else upper(trim(lcu_code)) end as sending_currency,
    try_cast("cc1 lcu amount" as double) as amount_lcu_200,
    try_cast("cc1 lcu fee" as double) as fee_lcu_200,
    try_cast("cc1 lcu fx rate" as double) as applied_rate_200,
    try_cast("cc1 fx margin" as double) as fx_margin_pct_200,
    try_cast("cc1 total cost %" as double) as total_cost_pct_200,
    try_cast("cc2 lcu amount" as double) as amount_lcu_500,
    try_cast("cc2 lcu fee" as double) as fee_lcu_500,
    try_cast("cc2 lcu fx rate" as double) as applied_rate_500,
    try_cast("cc2 fx margin" as double) as fx_margin_pct_500,
    try_cast("cc2 total cost %" as double) as total_cost_pct_500,
    try_cast("inter lcu bank fx" as double) as interbank_rate,
    lower(trim(transparent)) = 'yes' as is_rate_disclosed,
    cast(coalesce(try_strptime(trim("date"), '%d/%b/%Y'), try_strptime(left(trim("date"), 10), '%Y-%m-%d')) as date)
        as collected_on,
    source_sheet
from combined
