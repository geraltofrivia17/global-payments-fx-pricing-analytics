"""Download the sources, verify them and load them unchanged into the raw schema.

Every RPW value is loaded as text. Types are cast in dbt staging, where a failed cast is
visible and tested, instead of being guessed while reading the workbook.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import time
from pathlib import Path

import duckdb
import pandas as pd
import requests
from python_calamine import CalamineWorkbook

from .config import MANIFEST, RAW_DIR, WAREHOUSE, get_logger

log = get_logger("ingest")

RPW_SHEETS = {
    "Dataset (up to Q1 2016)": ("rpw_to_2016q1", 0),
    "Dataset (from Q2 2016)": ("rpw_from_2016q2", 0),
    "Countries": ("rpw_countries", 1),
}

# Columns the staging models read. A missing one means the source layout has changed.
COMMON_COLUMNS = {
    "id", "period", "source_code", "source_name", "source_region", "source_G8G20",
    "destination_code", "destination_name", "destination_region", "destination_G8G20",
    "firm", "firm_type", "speed actual", "cc1 lcu amount", "cc1 denomination amount",
    "cc1 lcu code", "cc1 lcu fee", "cc1 lcu fx rate", "cc1 fx margin", "cc1 total cost %",
    "cc2 lcu amount", "cc2 denomination amount", "cc2 lcu fee", "cc2 lcu fx rate",
    "cc2 fx margin", "cc2 total cost %", "inter lcu bank fx", "transparent", "date", "corridor",
}  # fmt: skip
EXPECTED_COLUMNS = {
    "rpw_to_2016q1": COMMON_COLUMNS | {"product", "sending location", "pick-up method", "coverage"},
    "rpw_from_2016q2": COMMON_COLUMNS
    | {"payment instrument", "access point", "pickup method", "receiving network coverage"},
}


class SourceError(RuntimeError):
    """The source file is missing, altered or laid out differently from the manifest."""


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1 << 20):
            digest.update(chunk)
    return digest.hexdigest()


def fetch(entry: dict, raw_dir: Path = RAW_DIR, attempts: int = 4) -> Path:
    """Return the local file, downloading it only when it is absent."""
    raw_dir.mkdir(parents=True, exist_ok=True)
    target = raw_dir / entry["file"]
    if not target.exists():
        partial = target.with_suffix(target.suffix + ".part")
        for attempt in range(1, attempts + 1):
            try:
                with requests.get(entry["url"], stream=True, timeout=120) as response:
                    response.raise_for_status()
                    with partial.open("wb") as handle:
                        for chunk in response.iter_content(1 << 20):
                            handle.write(chunk)
                partial.replace(target)
                break
            except requests.RequestException as error:
                if attempt == attempts:
                    raise SourceError(
                        f"Could not download {entry['file']}: {error}\n"
                        f"Download it by hand from {entry['landing_page']} "
                        f"and save it as {target}"
                    ) from error
                log.warning("attempt %s failed (%s); retrying", attempt, error)
                time.sleep(2**attempt)
    if entry["sha256"] and (actual := sha256(target)) != entry["sha256"]:
        raise SourceError(f"{target.name}: SHA-256 {actual} does not match the manifest")
    return target


def check_columns(table: str, columns: list[str]) -> None:
    missing = EXPECTED_COLUMNS.get(table, set()) - set(columns)
    if missing:
        raise SourceError(f"{table}: source columns missing: {sorted(missing)}")


def read_sheet(workbook: CalamineWorkbook, sheet: str, header_row: int) -> pd.DataFrame:
    rows = workbook.get_sheet_by_name(sheet).to_python()
    header = [str(v).strip() or f"unnamed_{i}" for i, v in enumerate(rows[header_row])]
    body = [[None if v == "" else str(v) for v in row] for row in rows[header_row + 1 :]]
    return pd.DataFrame(body, columns=header, dtype="object")


def read_workbook(path: Path) -> dict[str, pd.DataFrame]:
    """The three survey sheets as text. Parsing is slow, so the result is kept beside the file.

    The copy is named after the file's checksum: a different file can never be served from it.
    """
    folder = path.parent / "parsed"
    digest = sha256(path)[:16]
    kept = {name: folder / f"{digest}_{name}.parquet" for name, _ in RPW_SHEETS.values()}
    if all(p.exists() for p in kept.values()):
        tables = {name: pd.read_parquet(p) for name, p in kept.items()}
    else:
        workbook = CalamineWorkbook.from_path(str(path))
        tables = {
            name: read_sheet(workbook, sheet, row) for sheet, (name, row) in RPW_SHEETS.items()
        }
        folder.mkdir(exist_ok=True)
        for old in folder.glob("*.parquet"):
            old.unlink()
        for name, frame in tables.items():
            partial = kept[name].with_suffix(".part")
            frame.to_parquet(partial, index=False)
            partial.replace(kept[name])
    for name, frame in tables.items():
        check_columns(name, list(frame.columns))
    return tables


def read_flows(path: Path) -> pd.DataFrame:
    """Country-by-year inflows in long form. Footnotes and the total row are skipped."""
    workbook = CalamineWorkbook.from_path(str(path))
    rows = workbook.get_sheet_by_name(workbook.sheet_names[0]).to_python()
    years = {}
    for i, value in enumerate(rows[0][1:], start=1):
        text = str(value).strip().removesuffix(".0")
        if text.isdigit() and len(text) == 4:
            years[i] = int(text)
    records = []
    for row in rows[1:]:
        name = str(row[0]).strip()
        values = [row[i] if i < len(row) else "" for i in years]
        if not name or not any(isinstance(v, (int, float)) for v in values):
            continue
        for year, value in zip(years.values(), values, strict=True):
            number = float(value) if isinstance(value, (int, float)) else None
            records.append((name, year, number))
    return pd.DataFrame(records, columns=["country_name", "year", "usd_million"])


def read_wdi(path: Path) -> pd.DataFrame:
    meta, records = json.loads(path.read_text(encoding="utf-8"))
    if meta["pages"] != 1:
        raise SourceError("WDI response is paged; raise per_page in the manifest URL")
    return pd.DataFrame(
        [(r["countryiso3code"], int(r["date"]), r["value"]) for r in records
         if r["countryiso3code"] and r["value"] is not None],
        columns=["iso3", "year", "lcu_per_usd"],
    )  # fmt: skip


def load(tables: dict[str, pd.DataFrame], files: pd.DataFrame, warehouse: Path) -> None:
    """Replace the raw schema in one transaction, so a failed load leaves the old one."""
    warehouse.parent.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(warehouse)) as con:
        con.execute("begin")
        con.execute("create schema if not exists raw")
        for name, frame in (tables | {"source_files": files}).items():
            con.register("incoming", frame)
            con.execute(f'create or replace table raw."{name}" as select * from incoming')
            con.unregister("incoming")
        con.execute("commit")


def run(
    manifest_path: Path = MANIFEST, warehouse: Path = WAREHOUSE, raw_dir: Path = RAW_DIR
) -> dict[str, int]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    paths = {key: fetch(entry, raw_dir) for key, entry in manifest.items()}

    tables = read_workbook(paths["rpw"])
    tables["remittance_inflows"] = read_flows(paths["flows_inward"])
    tables["wdi_exchange_rates"] = read_wdi(paths["wdi_fx"])

    loaded_at = dt.datetime.now(dt.UTC).replace(microsecond=0, tzinfo=None)
    files = pd.DataFrame(
        {
            "source_key": key,
            "organisation": entry["organisation"],
            "dataset": entry["dataset"],
            "url": entry["url"],
            "file_name": entry["file"],
            "file_bytes": paths[key].stat().st_size,
            "sha256": sha256(paths[key]),
            "retrieved": entry["retrieved"],
            "licence": entry["licence"],
            "loaded_at": loaded_at,
        }
        for key, entry in manifest.items()
    )
    load(tables, files, warehouse)
    counts = {name: len(frame) for name, frame in tables.items()}
    for name, rows in counts.items():
        log.info("raw.%s: %s rows", name, f"{rows:,}")
    return counts


def main() -> None:
    try:
        # Use the operating system's certificate store, which corporate Windows PCs need.
        import truststore

        truststore.inject_into_ssl()
    except ImportError:
        pass
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=MANIFEST)
    run(parser.parse_args().manifest)


if __name__ == "__main__":
    main()
