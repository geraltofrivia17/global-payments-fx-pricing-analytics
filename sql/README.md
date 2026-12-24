# SQL analysis library

Eleven questions management asked, each answered by one self-contained query on the warehouse marts. They run in DuckDB after the pipeline has built `warehouse/payments.duckdb`:

```
duckdb warehouse/payments.duckdb -f sql/01_most_expensive_and_cheapest_corridors.sql
payments-pricing sql          # runs all eleven and prints row counts and timings
```

| File | Question | Main techniques |
|---|---|---|
| 01 | Which corridors cost most and least? | `RANK`, `QUALIFY`, conditional labels |
| 02 | Where is customer cost coming from, fees or exchange rates? | `ROW_NUMBER`, `LAG`, shares |
| 03 | Who looks cheap on fees but is not? | dual ranking, `HAVING` minimum sample |
| 04 | How much does fee-only comparison mislead customers? | `ARG_MIN`, market winners, `HAVING` |
| 05 | Are expensive corridors always the same ones? | `LEAD` over observed quarters, window shares, pivoted transition matrix |
| 06 | Banks, operators and digital: who is cheaper in the same market? | paired comparison, `FILTER`, sign share |
| 07 | What does sending a larger amount save? | self-join, `MEDIAN`, `GROUPING SETS` |
| 08 | Which providers price most consistently? | rolling standard deviation, `NTILE` |
| 09 | How far do shrunken survey amounts distort the headline? | tier matching, multi-level aggregation |
| 10 | Where could UK and German senders save most? | `ROW_NUMBER`, `STRING_AGG`, best-three average |
| 11 | Would the opportunity score have worked in the past? | point-in-time windows, `PERCENT_RANK`, ranked picks, forward join to the outcome |

All queries set `search_path` to `marts`. Costs are percentages of the amount sent; differences are in percentage points.
