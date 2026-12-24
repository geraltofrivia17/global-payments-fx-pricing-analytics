-- Two amounts per surveyed service: the fact must hold exactly twice the source rows.
with source_rows as (
    select (select count(*) from {{ source('raw', 'rpw_to_2016q1') }})
        + (select count(*) from {{ source('raw', 'rpw_from_2016q2') }}) as n
)
select n, (select count(*) from {{ ref('fct_transfer_pricing') }}) as fact_rows
from source_rows
where n * 2 <> fact_rows
