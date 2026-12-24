# Performance

Measured by `payments-pricing benchmark` on Darwin (18 CPU cores), Python 3.13.18, DuckDB 2.0.1. Timings vary by machine; rerun the command to get yours. Download time is not included, because the source file was already present.

| Step | Result |
|---|---|
| Read the workbook, check it and load the raw tables, first time | 5.2 s |
| The same again, with the parsed copy kept beside the file | 0.5 s |
| Build all models and run every dbt test | 4.0 s |
| Write the Power BI tables | 0.1 s |
| Write the web page | 0.1 s |
| Eleven queries in the SQL library, total | 55 ms (slowest 22 ms) |
| Source workbook | 50.8 MB |
| Warehouse file, all layers | 323.5 MB |
| Rebuilding from the same source gives identical marts | Yes: every row of every mart, numbers within 1e-9 |

## What the modelling bought

The same question, average cost per corridor and quarter since 2016 Q2, asked three ways (median of 15 runs):

| Where the query runs | Time |
|---|---|
| Raw text tables, casting on every read | 6.6 ms |
| Typed fact table, quality flags already set | 3.9 ms |
| Corridor summary | 2.4 ms |

## Changes tried

| What | Before | After | Note |
|---|---|---|---|
| Loading the workbook | 5.2 s every time | 0.5 s after the first | The parsed sheets are kept under the file's checksum, so a changed file is always read again |
| Reconciliation | 33 s, 34 checks | 27 s, 51 checks | Spot checks read the workbook with a second library, so they now run in their own process |
| Staging models stored as tables | As views: 244 MB when freshly built | 0.4 to 0.5 s faster, 300 MB | Rejected. Half a second is not worth 55 MB |
| Power BI refresh, 17 imported tables | First refresh after opening sometimes failed with a cyclic-reference message | About 8 s. The first refresh worked after each of ten openings | Desktop loaded the 17 queries in parallel and sometimes failed. Turning parallel loading off for this file stopped it. An earlier change to the model settings had looked like the cure, but the fault came back. Timed on a desktop PC from click to drawn page |
| Taking in a new release, real data | Not applicable | 37 s; rollback 0.4 s | Includes comparison, full rebuild, all dbt tests and an independent check |
| Web page, opened from disk in Chrome | Not applicable | 59 ms to load, 3 ms to redraw a section | 465 KB, or 152 KB when a server compresses it. No change was justified |

Trials that need a code change or another program, so the benchmark command cannot repeat them. They were timed by hand, some only once, so read them as a guide to size.

## Power BI data

Text hash keys do not compress. Replacing them with small integers and keeping only the columns the report uses reduced the price table from 13.2 MB to 4.5 MB.

## Choices not made

Incremental loading was considered and rejected. A full rebuild takes seconds, and the World Bank can revise earlier quarters, which an append-only load would miss.

<details><summary>Execution plan for the fact-table query</summary>

```
╭─ Summary ───────────╮
│ Total Time: 0.0021s │
╰─────────────────────╯
╭─ Projection ───────────────────────────────╮
│ Projections:                               │
│ __internal_decompress_string(#0),          │
│ __internal_decompress_string(#1), #2, #3   │
│ 12,932 rows                            0µs │
╰──────────────────────┬─────────────────────╯
╭─ Hash Group By ──────┴─────────────────────╮
│ Groups: #0, #1                             │
│ Aggregates: avg(#2), count_star()          │
│ 12,932 rows                            0µs │
╰──────────────────────┒┎────────────────────╯
╭─ Projection ─────────┚┖────────────────────╮
│ Projections: corridor_key, period_key,     │
│              total_cost_pct                │
│ 199,644 rows                           0µs │
╰──────────────────────┒┎────────────────────╯
╭─ Projection ─────────┚┖────────────────────╮
│ Projections:                               │
│ __internal_compress_string_ubigint(#0),    │
│ __internal_compress_string_ubigint(#1), #2 │
│ 199,644 rows                           0µs │
╰──────────────────────┒┎────────────────────╯
╭─ Table Scan ─────────┚┖────────────────────╮
│ Table: payments.marts.fct_transfer_pricing │
│ Type: Sequential Scan                      │
│ Projections: period_key, corridor_key,     │
│              total_cost_pct                │
│ Filters: is_headline, amount_usd = 200,    │
│          period_key >= '2016_2Q'           │
│ Row Groups Scanned: 5 / 5                  │
│ 199,644 rows                           0µs │
╰────────────────────────────────────────────╯
```

</details>
