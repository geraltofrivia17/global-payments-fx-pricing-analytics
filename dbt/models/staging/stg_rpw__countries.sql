-- World Bank country list shipped inside the RPW workbook (Q3 2025 classification).
select
    upper(trim("ISO 3166-1 alpha-3 country code")) as iso3,
    trim("Country name") as country_name,
    nullif(trim("Region"), '..') as region,
    nullif(trim("Income Group"), '..') as income_group,
    nullif(trim("G8/G20"), '..') as g20_membership
from {{ source('raw', 'rpw_countries') }}
where length(trim("ISO 3166-1 alpha-3 country code")) = 3
