# Source catalogue

Generated from `data/manifest.json`, which the pipeline uses to download and verify each file.

## Remittance Prices Worldwide, complete dataset (Data Catalog 0037898, resource DR0095523)

|  |  |
| --- | --- |
| Organisation | World Bank |
| File | `rpw_dataset_2011_2025_q3.xlsx` (xlsx, 50,780,339 bytes) |
| Download | https://datacatalogfiles.worldbank.org/ddh-published/0037898/DR0095523/rpw_dataset_2011_2025_q3.xlsx |
| Official page | https://datacatalog.worldbank.org/search/dataset/0037898/remittance-prices-worldwide |
| Source last updated | 2026-09-23 |
| Retrieved | 2026-12-15 |
| SHA-256 | `f1d7265b1856d61812c158d3d03fae686dbff58735deabe016a6bfe23482d2a8` |
| Coverage | 2011 Q1 to 2025 Q3; 54 observed quarters (2011 Q2, 2011 Q4, 2012 Q2, 2012 Q4 and 2025 Q2 were not collected) |
| Licence | Creative Commons Attribution 4.0, access class Public (Data Catalog). The workbook's terms also allow reuse with attribution |
| Limits | Price survey, not transactions. No volumes, customers or market shares. Source rows are not redistributed here. |

## Remittance inflows by country (Data Catalog 0066877, resource DR0095407)

|  |  |
| --- | --- |
| Organisation | World Bank / KNOMAD |
| File | `Inward_remittance_flows_(July_13_2025).xlsx` (xlsx, 77,878 bytes) |
| Download | https://datacatalogfiles.worldbank.org/ddh-published/0066877/DR0095407/Inward_remittance_flows_(July_13_2025).xlsx |
| Official page | https://datacatalog.worldbank.org/search/dataset/0066877 |
| Source last updated | 2025-07-13 |
| Retrieved | 2026-12-15 |
| SHA-256 | `91ed6e848573b708daa763f01662bcb08ce390400e707c0e99f62b580c4b687b` |
| Coverage | 2000 to 2024, annual, US$ million |
| Licence | ODbL |
| Limits | Country totals from all senders. Not a corridor volume. |

## World Development Indicators, PA.NUS.FCRF official exchange rate (LCU per US$, period average)

|  |  |
| --- | --- |
| Organisation | World Bank |
| File | `wdi_pa_nus_fcrf.json` (json, 1,019,453 bytes) |
| Download | https://api.worldbank.org/v2/country/all/indicator/PA.NUS.FCRF?format=json&date=2010:2025&per_page=20000 |
| Official page | https://data.worldbank.org/indicator/PA.NUS.FCRF |
| Source last updated | Not stated: live service |
| Retrieved | 2026-12-15 |
| SHA-256 | Recorded in `raw.source_files` when loaded, because the service revises the file |
| Coverage | 2010 to 2025, annual |
| Licence | CC BY 4.0 |
| Limits | Live API: revisions change the file, so the hash is recorded at load time instead of being enforced. Official rates can differ from market rates. |

## Sources considered and not used

| Source | Reason |
| --- | --- |
| World Bank / KNOMAD bilateral remittance matrix | Modelled estimates for a single year. Using them as corridor volumes would present an estimate as a measurement. |
| Remittance outflows by country | Available, but no question needed it. The opportunity score uses inflows to the receiving country. |
| Central bank daily exchange rates | The source already records the interbank rate on the collection day, and the margin was recalculated from it. |
