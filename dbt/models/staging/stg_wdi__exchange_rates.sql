select upper(iso3) as iso3, cast(year as integer) as year, cast(lcu_per_usd as double) as lcu_per_usd
from {{ source('raw', 'wdi_exchange_rates') }}
where lcu_per_usd > 0
