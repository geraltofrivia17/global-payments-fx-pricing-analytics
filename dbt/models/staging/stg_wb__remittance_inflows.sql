select trim(country_name) as country_name, cast(year as integer) as year, usd_million
from {{ source('raw', 'remittance_inflows') }}
-- Zero means "not reported" in this file (for example Cuba and Somalia), so it is treated as missing
where usd_million > 0 and country_name <> 'Total'
