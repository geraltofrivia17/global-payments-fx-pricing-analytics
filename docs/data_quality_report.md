# Data quality report

Generated from the warehouse. No source row is deleted: a problem sets a flag, and each analysis states which flags it respects.

## From download to analysis

| Stage | Rows | Change explained by |
| --- | --- | --- |
| Surveyed services in the workbook | 253,960 | 49,491 rows up to 2016 Q1 and 204,469 rows from 2016 Q2 |
| Prices in the fact table | 507,920 | Two amounts per service |
| Used in headline figures | 485,365 | Reasons below |
| Used to compare corridors | 437,455 | Also needs a comparable amount, an undistorted rate and parts that add up |

| Headline status | Prices | Share |
| --- | --- | --- |
| Included | 485,365 | 95.56% |
| Exchange rate not disclosed | 14,782 | 2.91% |
| Sent from Russia | 6,496 | 1.28% |
| Total cost missing | 1,277 | 0.25% |

## Checks

| Check | Dimension | Prices flagged | Share | In 2025 Q3 |
| --- | --- | --- | --- | --- |
| Surveyed amount no longer near US$200/500 | Historical comparability | 48,368 | 9.52% | 2,036 |
| Exchange rate not disclosed | Completeness | 14,836 | 2.92% | 0 |
| FX margin differs from quoted rates | Financial reconciliation | 3,657 | 0.74% | 3 |
| Total cost missing | Completeness | 1,277 | 0.25% | 35 |
| Repeat of an identical offer | Uniqueness | 1,071 | 0.21% | 2 |
| Official rate differs from market rate (margin below -5%) | Validity | 770 | 0.15% | 26 |
| Fee + FX margin differs from published total | Financial reconciliation | 471 | 0.09% | 0 |
| US$ amount stored with local currency code | Consistency | 436 | 0.09% | 28 |
| Collection date missing or unreadable | Timeliness | 0 | 0.00% | 0 |

Referential integrity, accepted values, uniqueness and not-null rules run as dbt tests on every build. Schema drift and altered files stop the load before anything is written.

## Missing values

| Field | Missing | Share |
| --- | --- | --- |
| fee_lcu | 1,308 | 0.26% |
| applied_rate | 1,388 | 0.27% |
| fx_margin_pct | 1,276 | 0.25% |
| total_cost_pct | 1,277 | 0.25% |
| amount_lcu | 104 | 0.02% |
| provider, corridor, period, collected_on | 0 | 0.00% |

## By year

| Year | Rate not disclosed | Amount drifted | Official rate distorted | Total missing |
| --- | --- | --- | --- | --- |
| 2011 | 1,122 | 3 | 20 | 8 |
| 2012 | 1,134 | 0 | 8 | 12 |
| 2013 | 2,116 | 0 | 20 | 25 |
| 2014 | 2,072 | 848 | 55 | 31 |
| 2015 | 1,400 | 1,657 | 18 | 72 |
| 2016 | 1,270 | 1,030 | 28 | 72 |
| 2017 | 1,414 | 1,120 | 38 | 54 |
| 2018 | 1,364 | 1,318 | 52 | 28 |
| 2019 | 1,348 | 4,062 | 14 | 74 |
| 2020 | 1,090 | 4,218 | 18 | 108 |
| 2021 | 506 | 1,760 | 31 | 176 |
| 2022 | 0 | 7,716 | 142 | 130 |
| 2023 | 0 | 10,438 | 109 | 241 |
| 2024 | 0 | 10,094 | 159 | 161 |
| 2025 | 0 | 4,104 | 58 | 85 |

The file holds no services with an undisclosed rate from 2022 onward; the source does not say why. The dollar was strong in 2022 and 2023, so more local amounts were worth well under their nominal value.

## Sending countries with the most flags

| Sent from | Amount drifted | Rate not disclosed | Rate distorted | All prices |
| --- | --- | --- | --- | --- |
| South Africa | 14,984 | 112 | 291 | 16,232 |
| Australia | 14,500 | 528 | 18 | 31,248 |
| Malaysia | 5,002 | 94 | 8 | 13,288 |
| Japan | 4,327 | 538 | 14 | 14,322 |
| Germany | 0 | 4,112 | 56 | 34,010 |
| France | 0 | 3,018 | 0 | 24,224 |
| Italy | 10 | 2,928 | 43 | 36,618 |
| Brazil | 2,224 | 26 | 8 | 2,836 |
| Norway | 2,184 | 22 | 0 | 3,724 |
| Kenya | 1,778 | 2 | 0 | 5,142 |
| Netherlands | 0 | 1,356 | 20 | 12,010 |
| Türkiye | 710 | 2 | 20 | 852 |

## Providers with the most flags

| Provider | Rate not disclosed | Rate distorted | Repeat offers | All prices |
| --- | --- | --- | --- | --- |
| Postbank | 1,452 | 0 | 0 | 2,776 |
| Banca Intesa SanPaolo | 1,232 | 0 | 0 | 2,124 |
| La Poste | 962 | 0 | 2 | 1,436 |
| Deutsche Bank | 868 | 0 | 0 | 1,560 |
| Unicredit Banca | 786 | 0 | 0 | 1,636 |
| Banca Monte dei Paschi di Siena | 746 | 0 | 0 | 1,618 |
| Societe Generale | 548 | 0 | 0 | 912 |
| ABN AMRO Bank | 540 | 0 | 0 | 760 |
| ING Bank/Postbank | 452 | 0 | 0 | 632 |
| Western Union | 116 | 68 | 206 | 83,524 |
| Banque Populaire | 386 | 0 | 0 | 654 |
| Hamburger Sparkasse | 288 | 2 | 0 | 486 |

## Provider names

903 spellings map to 879 providers. Case, accents, spaces and punctuation are matched automatically. Rebrands and misspellings are in `dbt/seeds/provider_aliases.csv`, each with a reason.
