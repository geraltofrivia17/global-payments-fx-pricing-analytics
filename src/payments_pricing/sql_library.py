"""Run the SQL analysis library and report rows and timings."""

from __future__ import annotations

import time

import duckdb

from .config import ROOT, WAREHOUSE, get_logger

log = get_logger("sql")


def run() -> dict[str, float]:
    timings = {}
    with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
        for path in sorted((ROOT / "sql").glob("[0-9]*.sql")):
            started = time.perf_counter()
            rows = con.execute(path.read_text(encoding="utf-8")).fetchall()
            timings[path.name] = 1000 * (time.perf_counter() - started)
            log.info("%-48s %3d rows  %6.1f ms", path.name, len(rows), timings[path.name])
    return timings


if __name__ == "__main__":
    run()
