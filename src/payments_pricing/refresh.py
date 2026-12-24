"""Take in a new World Bank release without risking the results already verified.

    payments-pricing refresh                 look for a new release, then download and process it
    payments-pricing refresh --file X.xlsx   process a file downloaded by hand
    payments-pricing rollback                put the previous release back

The new file is checked, compared with the current one and built into a separate warehouse. The
working warehouse is replaced only after every dbt test and a second calculation have passed.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
import pandas as pd
import requests
from python_calamine import CalamineWorkbook

from . import ingest
from .config import DBT_DIR, MANIFEST, RAW_DIR, RELEASE, ROOT, WAREHOUSE, get_logger

log = get_logger("refresh")
KEEP_ARCHIVES = 2
TABLES = ["rpw_to_2016q1", "rpw_from_2016q2"]
KEYS = ["id", "period"]
NUMERIC_FIELDS = {
    f"{tier} {field}"
    for tier in ("cc1", "cc2")
    for field in (
        "lcu amount",
        "denomination amount",
        "lcu fee",
        "lcu fx rate",
        "fx margin",
        "total cost %",
    )
} | {"inter lcu bank fx"}


class Rejected(RuntimeError):
    """The new file failed a check. The current release stays in place."""


class Unavailable(RuntimeError):
    """The source could not be reached."""


@dataclass
class Places:
    """Everything a refresh may read or replace. Tests point these at a temporary folder."""

    warehouse: Path = WAREHOUSE
    manifest: Path = MANIFEST
    release: Path = RELEASE
    raw_dir: Path = RAW_DIR
    archive: Path = ROOT / "warehouse" / "archive"
    reports: Path = ROOT / "warehouse" / "refresh"
    dbt_vars: dict = field(default_factory=dict)

    @property
    def marker(self) -> Path:
        return self.archive / "REPLACING"

    @property
    def replaced(self) -> list[Path]:
        return [self.warehouse, self.manifest, self.release]


def next_names(file_name: str) -> list[str]:
    """The names the next four quarterly releases would have, newest first."""
    stem = Path(file_name).stem.split(".")[0]
    year, quarter = int(stem.split("_")[-2]), int(stem[-1])
    names = []
    for _ in range(4):
        year, quarter = (year + 1, 1) if quarter == 4 else (year, quarter + 1)
        names.append(f"rpw_dataset_2011_{year}_q{quarter}.xlsx")
    return names[::-1]


def look_for_release(entry: dict) -> str:
    """Probe new names, then fetch the current file to catch same-size revisions by digest."""
    folder = entry["url"].rsplit("/", 1)[0]
    try:
        for name in next_names(entry["url"].rsplit("/", 1)[1]):
            reply = requests.head(f"{folder}/{name}", timeout=60, allow_redirects=True)
            if reply.status_code == 200:
                return f"{folder}/{name}"
        reply = requests.head(entry["url"], timeout=60, allow_redirects=True)
        reply.raise_for_status()
    except requests.RequestException as error:
        raise Unavailable(str(error)) from error
    return entry["url"]


def download(url: str, folder: Path) -> Path:
    target = folder / url.rsplit("/", 1)[1]
    try:
        with requests.get(url, stream=True, timeout=120) as reply:
            reply.raise_for_status()
            with target.open("wb") as handle:
                for chunk in reply.iter_content(1 << 20):
                    handle.write(chunk)
            expected = int(reply.headers.get("Content-Length", 0))
    except requests.RequestException as error:
        raise Unavailable(str(error)) from error
    if expected and target.stat().st_size != expected:
        raise Rejected(f"Incomplete download: {target.stat().st_size:,} of {expected:,} bytes")
    return target


def read(path: Path) -> dict[str, pd.DataFrame]:
    """Open the candidate and check it is whole and laid out as expected."""
    try:
        with zipfile.ZipFile(path) as book:
            broken = book.testzip()
        if broken:
            raise Rejected(f"Damaged file: {broken} cannot be read")
        workbook = CalamineWorkbook.from_path(str(path))
        sheets = {
            name: ingest.read_sheet(workbook, sheet, header)
            for sheet, (name, header) in ingest.RPW_SHEETS.items()
        }
    except Rejected:
        raise
    except Exception as error:
        raise Rejected(f"The file cannot be read as a complete workbook: {error}") from error
    for name in TABLES:
        try:
            ingest.check_columns(name, list(sheets[name].columns))
        except ingest.SourceError as error:
            raise Rejected(f"Layout changed. {error}") from error
    return sheets


def country_changes(old: pd.DataFrame, new: pd.DataFrame) -> dict:
    """Country codes are a separate grain from period/service keys."""
    code = "ISO 3166-1 alpha-3 country code"

    def indexed(frame):
        if code not in frame:
            raise Rejected(f"Country sheet is missing {code}")
        cleaned = frame[code].str.strip().str.upper()
        rows = frame[cleaned.str.len() == 3].copy()
        rows.index = cleaned.loc[rows.index]
        if not rows.index.is_unique or rows.empty:
            raise Rejected("Duplicate or missing country codes")
        return rows.drop(columns=code)

    a, b = indexed(old), indexed(new)
    shared = a.index.intersection(b.index)
    x, y = a.loc[shared].align(b.loc[shared], axis=1)
    changed = x.ne(y).fillna(True) & ~(x.isna() & y.isna())
    return {
        "added": len(b) - len(shared),
        "removed": len(a) - len(shared),
        "revised": int(changed.any(axis=1).sum()),
        "columns": {col: int(n) for col, n in changed.sum().items() if n},
    }


def compare(new: dict[str, pd.DataFrame], warehouse: Path) -> dict:
    """New quarters, lost quarters, and every row the World Bank added, removed or revised."""
    with duckdb.connect(str(warehouse), read_only=True) as con:
        old = {name: con.execute(f"select * from raw.{name}").df() for name in TABLES}
        countries = con.execute("select * from raw.rpw_countries").df()
    periods = {
        side: set().union(*(set(frames[n]["period"].dropna()) for n in TABLES))
        for side, frames in (("old", old), ("new", new))
    }
    result = {
        "new_periods": sorted(periods["new"] - periods["old"]),
        "lost_periods": sorted(periods["old"] - periods["new"]),
        "country_changes": country_changes(countries, new["rpw_countries"]),
        "new_columns": {n: sorted(set(new[n].columns) - set(old[n].columns)) for n in TABLES},
        "rows_before": sum(len(old[n]) for n in TABLES),
        "rows_after": sum(len(new[n]) for n in TABLES),
        "rows_removed": 0, "rows_added_to_old_periods": 0, "rows_revised": 0, "revised_by_period": {}, "revised_by_column": {},
    }  # fmt: skip
    for name in TABLES:
        # Compare every service attribute, including fields introduced by new releases.
        # Never silently discard one of two services sharing a key.
        frames = (old[name], new[name])
        if any(frame.duplicated(KEYS).any() or frame[KEYS].isna().any().any() for frame in frames):
            raise Rejected(f"{name}: duplicate or missing service key (id, period)")
        columns = sorted(set(old[name].columns).union(new[name].columns).difference(KEYS))
        a, b = (frame.set_index(KEYS).reindex(columns=columns) for frame in frames)
        shared = a.index.intersection(b.index)
        result["rows_removed"] += len(a) - len(shared)
        fresh = b.index.difference(a.index)
        result["rows_added_to_old_periods"] += int(
            (~fresh.get_level_values("period").isin(result["new_periods"])).sum()
        )
        x, y = a.loc[shared], b.loc[shared]
        # Nullable strings use three-valued comparisons. A transition to or from
        # a missing value is a revision, while two missing cells are unchanged.
        different = x.ne(y).fillna(True) & ~(x.isna() & y.isna())
        for column in NUMERIC_FIELDS.intersection(columns):
            rows = different[column]
            if rows.any():
                n, m = (pd.to_numeric(s[rows], errors="coerce") for s in (x[column], y[column]))
                same_number = n.notna() & m.notna() & n.eq(m)
                different.loc[rows, column] = ~same_number
        hit = different.any(axis=1)
        result["rows_revised"] += int(hit.sum())
        for period, count in hit[hit].groupby(level="period").size().items():
            result["revised_by_period"][period] = result["revised_by_period"].get(period, 0) + int(count)  # fmt: skip
        for column in columns:
            if different[column].any():
                result["revised_by_column"][column] = result["revised_by_column"].get(column, 0) + int(different[column].sum())  # fmt: skip
    return result


def judge(change: dict) -> None:
    """Changes too large to accept without a person looking at them."""
    if change["lost_periods"]:
        raise Rejected(f"Quarters missing from the new file: {', '.join(change['lost_periods'])}")
    if change["rows_removed"] > 0.05 * change["rows_before"]:
        raise Rejected(f"{change['rows_removed']:,} existing rows are missing from the new file")


def build(source: Path, entry: dict, places: Places, work: Path, headline: str) -> Path:
    """Load and test the candidate in its own warehouse file."""
    manifest = json.loads(places.manifest.read_text("utf-8")) | {"rpw": entry}
    raw = work / "raw"
    raw.mkdir()
    for key, item in manifest.items():
        shutil.copy(source if key == "rpw" else places.raw_dir / item["file"], raw / item["file"])
    (work / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    candidate = work / "candidate.duckdb"
    ingest.run(work / "manifest.json", candidate, raw)
    variables = json.dumps(places.dbt_vars | {"headline_period": headline})
    result = subprocess.run(
        [str(Path(sys.executable).parent / "dbt"), "build", "--profiles-dir", ".", "--vars", variables, "--target-path", str(work / "target")],
        cwd=DBT_DIR, env=os.environ | {"PAYMENTS_WAREHOUSE": str(candidate)}, capture_output=True, text=True,
    )  # fmt: skip
    if result.returncode:
        lines = [x for x in result.stdout.splitlines() if "Failure in" in x or "Error in" in x]
        raise Rejected("Data tests failed: " + "; ".join(x.split("  ")[-1] for x in lines[:5]))
    return candidate


def reconcile(sheets: dict[str, pd.DataFrame], candidate: Path) -> list[dict]:
    """Average, median and count of every quarter, calculated from the file without the warehouse."""
    d = pd.concat([sheets[n][["period", "source_code", "transparent", "cc1 total cost %", "cc2 total cost %"]] for n in TABLES])  # fmt: skip
    d = d[d["transparent"].str.strip().str.lower().eq("yes") & d["source_code"].ne("RUS")]
    with duckdb.connect(str(candidate), read_only=True) as con:
        marts = con.execute("""
            select period_key, amount_usd, count(*) as n, avg(total_cost_pct) as mean, median(total_cost_pct) as median
            from marts.fct_transfer_pricing where is_headline group by all""").df().set_index(["period_key", "amount_usd"])  # fmt: skip
    rows = []
    for amount, column in ((200, "cc1 total cost %"), (500, "cc2 total cost %")):
        values = pd.to_numeric(d[column], errors="coerce")
        own = values.groupby(d["period"]).agg(["count", "mean", "median"])
        for period, r in own.iterrows():
            m = marts.loc[(period, amount)]
            rows.append(
                {
                    "period": period,
                    "amount": amount,
                    "agrees": bool(
                        r["count"] == m["n"] and abs(r["mean"] - m["mean"]) < 1e-9 and abs(r["median"] - m["median"]) < 1e-9
                    ),
                    "file_mean": float(r["mean"]),
                    "warehouse_mean": float(m["mean"]),
                }
            )  # fmt: skip
    wrong = [r for r in rows if not r["agrees"]]
    if wrong or len(rows) != len(marts):
        first = wrong[0] if wrong else {"period": "a quarter is missing"}
        raise Rejected(f"Reconciliation failed for {len(wrong)} of {len(rows)} checks, first {first}")  # fmt: skip
    return rows


def archive(places: Places) -> Path:
    """Copy the working release aside, with checksums, before anything is replaced."""
    stamp = dt.datetime.now(dt.UTC).strftime("%Y%m%dT%H%M%S%f")
    folder = places.archive / stamp
    folder.mkdir(parents=True)
    for path in places.replaced:
        shutil.copy2(path, folder / path.name)
    sums = {p.name: ingest.sha256(folder / p.name) for p in places.replaced}
    (folder / "checksums.json").write_text(json.dumps(sums, indent=2), encoding="utf-8")
    return folder


def restore(folder: Path, places: Places) -> None:
    sums = json.loads((folder / "checksums.json").read_text("utf-8"))
    for path in places.replaced:
        if ingest.sha256(folder / path.name) != sums[path.name]:
            raise RuntimeError(f"{folder / path.name} is damaged, so nothing was restored")
    for path in places.replaced:
        swap(folder / path.name, path)


def swap(source: Path, target: Path) -> None:
    """Replace a file in one step, so it is never half written."""
    beside = target.with_suffix(target.suffix + ".new")
    shutil.copy2(source, beside)
    os.replace(beside, target)


def promote(candidate: Path, work: Path, release: dict, places: Places) -> Path:
    saved = archive(places)
    places.marker.write_text(saved.name, encoding="utf-8")
    (work / "release.json").write_text(json.dumps(release, indent=2) + "\n", encoding="utf-8")
    swap(candidate, places.warehouse)
    swap(work / "manifest.json", places.manifest)
    swap(work / "release.json", places.release)
    places.marker.unlink()
    for old in sorted(p for p in places.archive.iterdir() if p.is_dir())[:-KEEP_ARCHIVES]:
        shutil.rmtree(old)
    return saved


def recover(places: Places) -> bool:
    """If the last replacement was interrupted, put the archived release back first."""
    if not places.marker.exists():
        return False
    restore(places.archive / places.marker.read_text("utf-8").strip(), places)
    places.marker.unlink()
    return True


def rollback(places: Places | None = None) -> str:
    places = places or Places()
    recover(places)
    saved = sorted(p for p in places.archive.glob("*") if p.is_dir())
    if not saved:
        raise SystemExit("There is no earlier release to go back to.")
    restore(saved[-1], places)
    shutil.rmtree(saved[-1])
    period = json.loads(places.release.read_text("utf-8"))["headline_period"]
    log.info("restored the release ending %s. Run `payments-pricing outputs` next.", period)
    return period


def report(summary: dict, places: Places) -> None:
    places.reports.mkdir(parents=True, exist_ok=True)
    name = summary["checked_at"].replace(":", "").replace("-", "")
    (places.reports / f"{name}.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    lines = [f"# Refresh {summary['checked_at']}", "", f"**{summary['status']}.** {summary['detail']}", ""]  # fmt: skip
    change = summary.get("changes")
    if change:
        lines += ["| Change | Count |", "|---|---|", f"| New quarters | {', '.join(change['new_periods']) or 'None'} |",
                  f"| Rows before and after | {change['rows_before']:,} and {change['rows_after']:,} |", f"| Earlier rows revised | {change['rows_revised']:,} |",
                  f"| Earlier rows removed | {change['rows_removed']:,} |", f"| Rows added to earlier quarters | {change['rows_added_to_old_periods']:,} |", ""]  # fmt: skip
        countries = change["country_changes"]
        lines += [
            "| Country records added | " + str(countries["added"]) + " |",
            "| Country records removed | " + str(countries["removed"]) + " |",
            "| Country records revised | " + str(countries["revised"]) + " |",
        ]
        for title, part in (("Country revisions by column",countries["columns"]), ("Revised rows by quarter", change["revised_by_period"]), ("Revised values by column", change["revised_by_column"])):  # fmt: skip
            if part:
                lines += [
                    f"## {title}",
                    "",
                    *[f"- {k}: {v:,}" for k, v in sorted(part.items())],
                    "",
                ]
    (places.reports / f"{name}.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


def run(file: Path | None = None, places: Places | None = None) -> dict:
    places = places or Places()
    now = dt.datetime.now(dt.UTC).replace(microsecond=0)
    summary = {"checked_at": now.isoformat().replace("+00:00", "Z"), "status": "", "detail": ""}
    if recover(places):
        summary["recovered"] = "An interrupted refresh was found and the earlier release restored"
        log.warning(summary["recovered"])
    entry = json.loads(places.manifest.read_text("utf-8"))["rpw"]
    current = json.loads(places.release.read_text("utf-8"))
    with tempfile.TemporaryDirectory(prefix="refresh_") as folder:
        work = Path(folder)
        try:
            url = entry["url"]
            if file is None:
                url = look_for_release(entry)
                (work / "download").mkdir()
                file = download(url, work / "download")
            elif not Path(file).exists():
                raise Unavailable(f"{file} does not exist")
            digest = ingest.sha256(Path(file))
            known = entry["sha256"] or ingest.sha256(places.raw_dir / entry["file"])
            if digest == known:
                summary |= {"status": "No new data", "detail": "The checksum equals the file already loaded."}  # fmt: skip
                return summary
            sheets = read(Path(file))
            change = compare(sheets, places.warehouse)
            summary["changes"] = change
            judge(change)
            periods = sorted(set().union(*(set(sheets[n]["period"].dropna()) for n in TABLES)))
            headline = periods[-1]
            name = Path(file).name
            if (places.raw_dir / name).exists():  # Same name, new content: keep both
                name = f"{Path(name).stem.split('.')[0]}.{digest[:8]}.xlsx"
            fresh = entry | {
                "file": name, "url": url, "bytes": Path(file).stat().st_size, "sha256": digest, "retrieved": now.date().isoformat(),
                "coverage": f"{periods[0].replace('_', ' ')} to {headline.replace('_', ' ')}; {len(periods)} observed quarters",
            }  # fmt: skip
            candidate = build(Path(file), fresh, places, work, headline)
            summary["reconciled_checks"] = len(reconcile(sheets, candidate))
            if not (places.raw_dir / name).exists():
                shutil.copy2(file, places.raw_dir / name)
            # A revision to the same quarter also invalidates previous narrative sign-off.
            updated = current | {"headline_period": headline}
            if current.get("text_reviewed_for") == headline:
                updated["text_reviewed_for"] = None
            summary["archived_as"] = promote(candidate, work, updated, places).name
            summary |= {"status": "Accepted", "detail": f"The warehouse now ends at {headline.replace('_', ' ')}. Run `payments-pricing outputs` next."}  # fmt: skip
        except Unavailable as error:
            summary |= {"status": "Source unavailable", "detail": f"Nothing was changed. {error}"}
        except Rejected as error:
            summary |= {"status": "Rejected", "detail": f"Nothing was changed. {error}"}
        finally:
            report(summary, places)
            log.info("%s. %s", summary["status"], summary["detail"])
    return summary
