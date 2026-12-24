# Architecture

```mermaid
flowchart LR
  A[World Bank files] -->|download, SHA-256, column check| B[(DuckDB raw<br/>all text)]
  B --> C[staging<br/>types and names]
  C --> D[intermediate<br/>costs, flags, ranks]
  D --> E[marts<br/>star schema]
  E --> F[Statistics and<br/>score sensitivity]
  F --> G[facts.json]
  E --> H[Power BI]
  F --> H
  E --> I[Excel model]
  E --> J[Web page]
  G --> K[Memo, slides, report]
  A -.->|separate pandas path| L[Reconciliation]
  E -.-> L
  I -.-> L
  J -.-> L
```

Backtest, regressions, provider history and income groups sit in the statistics box. Each is one Python module that reads the marts and writes one JSON file, which the documents and Power BI then read. A new World Bank release goes through the same path on a copy first: see [taking in a release](reproducibility.md#taking-in-a-new-world-bank-release).

One machine, one file-based database, one command. The data is 254,000 rows and changes a few times a year, so a server, a scheduler or a cloud warehouse would add cost without adding reliability.

## Lineage

```mermaid
flowchart LR
  r1[raw.rpw_to_2016q1] --> s1[stg_rpw__services]
  r2[raw.rpw_from_2016q2] --> s1
  r3[raw.rpw_countries] --> s2[stg_rpw__countries]
  r4[raw.wdi_exchange_rates] --> s3[stg_wdi__exchange_rates]
  r5[raw.remittance_inflows] --> s4[stg_wb__remittance_inflows]
  s1 --> i1[int_transfer_quotes]
  s3 --> i1
  s1 --> i2[int_providers]
  i1 --> i3[int_provider_offers]
  i2 --> i3
  s2 --> d1[dim_country] --> d2[dim_corridor]
  s4 --> d1
  s1 --> d2
  i1 --> f1[fct_transfer_pricing]
  i2 --> f1
  i3 --> f2[fct_provider_performance]
  i1 --> f3[fct_corridor_summary]
  i3 --> f3
  i1 --> f4[fct_market_trends]
  f3 --> i4[int_opportunity_factors] --> f5[fct_pricing_opportunity]
  d1 --> i4
  i1 --> f6[fct_data_quality]
  i1 --> f7[rpt_published_reconciliation]
```

`payments-pricing dbt-docs` builds the interactive version with every column and test.

## Star schema

```mermaid
erDiagram
  dim_date ||--o{ fct_transfer_pricing : period_key
  dim_corridor ||--o{ fct_transfer_pricing : corridor_key
  dim_country ||--o{ fct_transfer_pricing : "sending_iso3, receiving_iso3"
  dim_provider ||--o{ fct_transfer_pricing : provider_key
  dim_provider_type ||--o{ fct_transfer_pricing : provider_type_key
  dim_service ||--o{ fct_transfer_pricing : service_key
  dim_transfer_amount ||--o{ fct_transfer_pricing : amount_usd
  dim_date ||--o{ fct_provider_performance : period_key
  dim_corridor ||--o{ fct_provider_performance : corridor_key
  dim_provider ||--o{ fct_provider_performance : provider_key
  dim_date ||--o{ fct_corridor_summary : period_key
  dim_corridor ||--o{ fct_corridor_summary : corridor_key
  dim_corridor ||--o{ fct_pricing_opportunity : corridor_key
  dim_date ||--o{ fct_market_trends : period_key
  dim_date ||--o{ fct_data_quality : period_key
```

| Fact | One row is | Why it exists |
|---|---|---|
| `fct_transfer_pricing` | A surveyed service at one amount | Source detail. Every average comes from here |
| `fct_provider_performance` | A provider in a corridor, quarter and amount | Ranks need one offer per provider |
| `fct_corridor_summary` | A corridor, quarter and amount | Spread, best three and change over time |
| `fct_market_trends` | A market segment, quarter and amount | Matches the cuts in World Bank reports |
| `fct_pricing_opportunity` | An eligible corridor under one strategy | Scores |
| `fct_data_quality` | A check in a quarter | Monitoring |

Country plays two roles, sending and receiving. In Power BI it is two tables, so each can be filtered on its own.

**Tables considered and left out.** Payment method, receiving method, channel and speed are one dimension (`dim_service`), because they are only ever filtered together and separate tables would hold a handful of rows each. Currency is an attribute of the price, since each sending country has one.
