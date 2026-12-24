"""Measure the pipeline on this machine and write docs/performance.md. Nothing is estimated."""

from __future__ import annotations

import json
import os
import platform
import shutil
import statistics
import subprocess
import tempfile
import time
from pathlib import Path

import duckdb

from . import dashboard, ingest, powerbi_data, sql_library
from .config import (
    DBT_DIR,
    HEADLINE_PERIOD,
    MANIFEST,
    RAW_DIR,
    ROOT,
    WAREHOUSE,
    dbt_command,
    get_logger,
)

log = get_logger("benchmark")

RAW_QUERY = """
    select "source_code" || '-' || "destination_code" as corridor, period, avg(cast("cc1 total cost %" as double)) as cost, count(*) as n
    from raw.rpw_from_2016q2 where lower(transparent) = 'yes' and source_code <> 'RUS' and "cc1 total cost %" is not null group by all"""
MART_QUERY = """
    select corridor_key, period_key, avg(total_cost_pct) as cost, count(*) as n from marts.fct_transfer_pricing
    where is_headline and amount_usd = 200 and period_key >= '2016_2Q' group by all"""
SUMMARY_QUERY = "select corridor_key, period_key, avg_total_cost_pct, service_count from marts.fct_corridor_summary where amount_usd = 200 and period_key >= '2016_2Q'"


def timed(action) -> float:
    started = time.perf_counter()
    action()
    return time.perf_counter() - started


def median_ms(con, sql: str, runs: int = 15) -> float:
    con.execute(sql).fetchall()
    return 1000 * statistics.median(timed(lambda: con.execute(sql).fetchall()) for _ in range(runs))


def run() -> None:
    size = lambda path: path.stat().st_size / 1e6  # noqa: E731
    with tempfile.TemporaryDirectory() as folder:
        copy = Path(folder) / "bench.duckdb"
        # First run on a machine: no parsed copy of the workbook exists yet
        fresh = Path(folder) / "raw"
        shutil.copytree(RAW_DIR, fresh, ignore=shutil.ignore_patterns("parsed"))
        first_s = timed(lambda: ingest.run(warehouse=copy, raw_dir=fresh))
        ingest_s = timed(lambda: ingest.run(warehouse=copy, raw_dir=fresh))
        command = [
            dbt_command(),
            "build",
            "--profiles-dir",
            ".",
            "--quiet",
            "--vars",
            f"headline_period: {HEADLINE_PERIOD}",
            "--target-path",
            folder,
        ]
        dbt_s = timed(
            lambda: subprocess.run(
                command,
                cwd=DBT_DIR,
                check=True,
                env=os.environ | {"PAYMENTS_WAREHOUSE": str(copy)},
                capture_output=True,
            )
        )
        identical = same_content(WAREHOUSE, copy)

        with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
            queries = [median_ms(con, q) for q in (RAW_QUERY, MART_QUERY, SUMMARY_QUERY)]
            before, after = Path(folder) / "hash.parquet", Path(folder) / "integer.parquet"
            con.execute(
                f"copy (select * exclude (quote_key, service_id) from marts.fct_transfer_pricing) to '{before.as_posix()}' (format parquet, compression snappy)"
            )
            exported = ROOT / "powerbi" / "data" / "prices.parquet"
            plan = con.execute("explain analyze " + MART_QUERY).fetchall()[0][1]
        fact_before, fact_after = (
            size(before),
            size(exported) if exported.exists() else float("nan"),
        )
        del after
    extracts_s, page_s = timed(powerbi_data.run), timed(dashboard.run)
    trials = json.loads((ROOT / "config" / "performance_trials.json").read_text(encoding="utf-8"))
    recorded = "\n".join(
        f"| {t['what']} | {t['before'] or 'Not applicable'} | {t['after']} | {t['how']} |"
        for t in trials["trials"]
    )
    library = sql_library.run()
    source = RAW_DIR / json.loads(MANIFEST.read_text(encoding="utf-8"))["rpw"]["file"]
    text = f"""# Performance

Measured by `payments-pricing benchmark` on {platform.system()} ({os.cpu_count()} CPU cores), Python {platform.python_version()}, DuckDB {duckdb.__version__}. Timings vary by machine; rerun the command to get yours. Download time is not included, because the source file was already present.

| Step | Result |
|---|---|
| Read the workbook, check it and load the raw tables, first time | {first_s:.1f} s |
| The same again, with the parsed copy kept beside the file | {ingest_s:.1f} s |
| Build all models and run every dbt test | {dbt_s:.1f} s |
| Write the Power BI tables | {extracts_s:.1f} s |
| Write the web page | {page_s:.1f} s |
| Eleven queries in the SQL library, total | {sum(library.values()):.0f} ms (slowest {max(library.values()):.0f} ms) |
| Source workbook | {size(source):.1f} MB |
| Warehouse file, all layers | {size(WAREHOUSE):.1f} MB |
| Rebuilding from the same source gives identical marts | {"Yes: every row of every mart, numbers within 1e-9" if identical else "NO"} |

## What the modelling bought

The same question, average cost per corridor and quarter since 2016 Q2, asked three ways (median of 15 runs):

| Where the query runs | Time |
|---|---|
| Raw text tables, casting on every read | {queries[0]:.1f} ms |
| Typed fact table, quality flags already set | {queries[1]:.1f} ms |
| Corridor summary | {queries[2]:.1f} ms |

## Changes tried

| What | Before | After | Note |
|---|---|---|---|
| Loading the workbook | {first_s:.1f} s every time | {ingest_s:.1f} s after the first | The parsed sheets are kept under the file's checksum, so a changed file is always read again |
{recorded}

{trials["note"]}

## Power BI data

Text hash keys do not compress. Replacing them with small integers and keeping only the columns the report uses reduced the price table from {fact_before:.1f} MB to {fact_after:.1f} MB.

## Choices not made

Incremental loading was considered and rejected. A full rebuild takes seconds, and the World Bank can revise earlier quarters, which an append-only load would miss.

<details><summary>Execution plan for the fact-table query</summary>

```
{plan.strip()}
```

</details>
"""
    (ROOT / "docs" / "performance.md").write_text(text, encoding="utf-8", newline="\n")
    log.info("ingest %.1fs, dbt %.1fs, identical rebuild: %s", ingest_s, dbt_s, identical)


def same_content(first: Path, second: Path) -> bool:
    """Compare every mart table row by row on its key: text exactly, numbers within 1e-9."""
    with duckdb.connect() as con:
        con.execute(f"attach '{first}' as a (read_only)")
        con.execute(f"attach '{second}' as b (read_only)")
        listing = "select {} from {} where database_name = 'a' and schema_name = 'marts'"
        tables = [
            r[0] for r in con.execute(listing.format("table_name", "duckdb_tables()")).fetchall()
        ]
        for table in tables:
            columns = con.execute(
                listing.format("column_name, data_type", "duckdb_columns()")
                + f" and table_name = '{table}' order by column_index"
            ).fetchall()
            key = columns[0][0]
            same = " and ".join(
                f'(x."{c}" is not distinct from y."{c}"'
                + (f' or abs(x."{c}" - y."{c}") <= 1e-9)' if kind == "DOUBLE" else ")")
                for c, kind in columns
            )
            different = con.execute(
                f'select count(*) from a.marts.{table} x full join b.marts.{table} y on x."{key}" = y."{key}" where not coalesce({same}, false)'
            ).fetchone()[0]
            if different:
                log.warning("marts.%s: %s rows differ after a rebuild", table, different)
                return False
    return bool(tables)


if __name__ == "__main__":
    run()
