-- One row per observed quarter. period_index numbers the observed quarters without gaps, so
-- LAG-style comparisons use "previous observed quarter" and never assume an even calendar.
with periods as (select distinct period, year, quarter from {{ ref('stg_rpw__services') }})

select
    period as period_key,
    year,
    quarter,
    year || ' Q' || quarter as period_label,
    make_date(year, quarter * 3 - 2, 1) as quarter_start,
    cast(row_number() over (order by year, quarter) as integer) as period_index,
    cast(row_number() over (order by year desc, quarter desc) as integer) as recency,
    cast(coalesce((year * 4 + quarter) - lag(year * 4 + quarter) over (order by year, quarter), 1) as integer)
        as quarters_since_previous,
    period = '{{ var("headline_period") }}' as is_headline_period,
    period >= '2016_2Q' as has_payment_detail
from periods
