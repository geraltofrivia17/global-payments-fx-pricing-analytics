"""The safe refresh, on synthetic releases. Each case states what must happen to the working files."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest
import synthetic_source as source

from payments_pricing import ingest, refresh
from payments_pricing.config import DBT_DIR

FIXTURE = {"full_source": False, "min_providers": 3}
EARLIER = source.PERIODS[:-1]
TOTAL = source.NEW.index("cc1 total cost %")
FEE = source.NEW.index("cc1 lcu fee")
AMOUNT = source.NEW.index("cc1 lcu amount")


@pytest.fixture(scope="module")
def verified(tmp_path_factory):
    """A working release that ends one quarter early."""
    folder = tmp_path_factory.mktemp("verified")
    manifest = source.build(folder, periods=EARLIER)
    (folder / "release.json").write_text(json.dumps({"headline_period": EARLIER[-1], "text_reviewed_for": EARLIER[-1]}))  # fmt: skip
    ingest.run(manifest, folder / "payments.duckdb", folder / "raw")
    subprocess.run(
        [str(Path(sys.executable).parent / "dbt"), "build", "--profiles-dir", ".", "--quiet", "--vars",
         json.dumps(FIXTURE | {"headline_period": EARLIER[-1]}), "--target-path", str(folder / "target")],
        cwd=DBT_DIR, env=os.environ | {"PAYMENTS_WAREHOUSE": str(folder / "payments.duckdb")}, check=True,
    )  # fmt: skip
    return folder


@pytest.fixture
def places(verified, tmp_path):
    home = tmp_path / "home"
    shutil.copytree(verified, home, ignore=shutil.ignore_patterns("target"))
    return refresh.Places(
        home / "payments.duckdb", home / "manifest.json", home / "release.json", home / "raw",
        home / "archive", home / "reports", FIXTURE,
    )  # fmt: skip


def state(places):
    return {p.name: ingest.sha256(p) for p in places.replaced}


def release(folder, **options):
    source.build(folder, **options)
    return folder / "raw" / "rpw.xlsx"


def periods(places):
    with duckdb.connect(str(places.warehouse), read_only=True) as con:
        return con.execute("select max(period_key), count(*) from marts.dim_date").fetchone()


def test_no_new_data_changes_nothing(places):
    before = state(places)
    assert refresh.run(places.raw_dir / "rpw.xlsx", places)["status"] == "No new data"
    assert state(places) == before


def test_new_quarter_is_accepted_and_can_be_rolled_back(places, tmp_path):
    before = state(places)
    result = refresh.run(release(tmp_path / "new"), places)
    assert result["status"] == "Accepted"
    assert result["changes"]["new_periods"] == ["2025_3Q"]
    assert result["changes"]["rows_revised"] == 0
    assert result["reconciled_checks"] == 2 * len(source.PERIODS)
    assert periods(places) == ("2025_3Q", len(source.PERIODS))
    assert json.loads(places.release.read_text())["headline_period"] == "2025_3Q"
    # The words were written for the earlier quarter, so they stay marked as not yet reviewed
    assert json.loads(places.release.read_text())["text_reviewed_for"] == EARLIER[-1]
    # Running the same file again does nothing
    accepted = state(places)
    assert refresh.run(tmp_path / "new" / "raw" / "rpw.xlsx", places)["status"] == "No new data"
    assert state(places) == accepted
    assert refresh.rollback(places) == EARLIER[-1]
    assert state(places) == before


def test_revised_history_is_counted(places, tmp_path):
    def edit(rows):
        for row in rows["new"][:5]:
            row[FEE] = round(row[FEE] + 1, 2)
            margin = row[source.NEW.index("cc1 fx margin")]
            row[TOTAL] = round(100 * row[FEE] / row[AMOUNT] + margin, 2)

    result = refresh.run(release(tmp_path / "new", periods=EARLIER, edit=edit), places)
    assert result["status"] == "Accepted"
    assert result["changes"]["rows_revised"] == 5
    assert json.loads(places.release.read_text())["text_reviewed_for"] is None
    assert result["changes"]["revised_by_column"] == {"cc1 lcu fee": 5, "cc1 total cost %": 5}
    assert result["changes"]["new_periods"] == []


def test_changed_layout_is_rejected(places, tmp_path):
    before = state(places)
    header = ["renamed" if c == "cc1 fx margin" else c for c in source.NEW]
    result = refresh.run(release(tmp_path / "new", new_header=header), places)
    assert result["status"] == "Rejected"
    assert "cc1 fx margin" in result["detail"]
    assert state(places) == before


def test_missing_quarter_is_rejected(places, tmp_path):
    before = state(places)
    kept = [p for p in source.PERIODS if p != "2024_2Q"]
    result = refresh.run(release(tmp_path / "new", periods=kept), places)
    assert result["status"] == "Rejected"
    assert "2024_2Q" in result["detail"]
    assert state(places) == before


def test_incomplete_file_is_rejected(places, tmp_path):
    before = state(places)
    whole = release(tmp_path / "new").read_bytes()
    short = tmp_path / "short.xlsx"
    short.write_bytes(whole[: len(whole) // 2])
    assert refresh.run(short, places)["status"] == "Rejected"
    assert state(places) == before


def test_source_unavailable_changes_nothing(places, monkeypatch):
    before = state(places)

    def offline(*args, **kwargs):
        raise refresh.requests.ConnectionError("offline")

    manifest = json.loads(places.manifest.read_text())
    manifest["rpw"]["url"] = "https://example.org/x/rpw_dataset_2011_2025_q1.xlsx"
    places.manifest.write_text(json.dumps(manifest))
    before = state(places)
    monkeypatch.setattr(refresh.requests, "head", offline)
    assert refresh.run(None, places)["status"] == "Source unavailable"
    assert state(places) == before


def test_failed_reconciliation_is_rejected(places, tmp_path, monkeypatch):
    """The warehouse is tampered with after it is built, as a wrong model would do."""
    before = state(places)
    honest = refresh.build

    def tampered(*args):
        candidate = honest(*args)
        with duckdb.connect(str(candidate)) as con:
            con.execute("update marts.fct_transfer_pricing set total_cost_pct = total_cost_pct + 0.01 where period_key = '2024_1Q'")  # fmt: skip
        return candidate

    monkeypatch.setattr(refresh, "build", tampered)
    result = refresh.run(release(tmp_path / "new"), places)
    assert result["status"] == "Rejected"
    assert "Reconciliation failed" in result["detail"]
    assert state(places) == before


def test_failed_data_test_is_rejected(places, tmp_path):
    """Totals that no longer equal fee plus margin must be stopped by the dbt tests."""
    before = state(places)

    def edit(rows):
        for row in rows["new"]:
            row[TOTAL] = row[TOTAL] + 3

    result = refresh.run(release(tmp_path / "new", edit=edit), places)
    assert result["status"] == "Rejected"
    assert "Data tests failed" in result["detail"]
    assert state(places) == before


def test_interrupted_replacement_is_repaired(places):
    before = state(places)
    saved = refresh.archive(places)
    places.marker.write_text(saved.name)
    places.warehouse.write_bytes(b"half written")
    result = refresh.run(places.raw_dir / "rpw.xlsx", places)
    assert "recovered" in result
    assert state(places) == before


def test_newer_file_names_are_tried_in_order():
    names = refresh.next_names("rpw_dataset_2011_2025_q3.1a2b3c4d.xlsx")
    assert names == [f"rpw_dataset_2011_{n}.xlsx" for n in ("2026_q3", "2026_q2", "2026_q1", "2025_q4")]  # fmt: skip


def test_every_check_leaves_a_report(places):
    refresh.run(places.raw_dir / "rpw.xlsx", places)
    assert "No new data" in next(places.reports.glob("*.md")).read_text()


@pytest.mark.parametrize(
    "field",
    [
        "cc1 lcu amount",
        "cc2 lcu amount",
        "cc2 lcu fx rate",
        "cc1 lcu code",
        "destination_code",
        "payment instrument",
        "date",
    ],
)
def test_individual_service_revision_is_reported(places, field):
    sheets = refresh.read(places.raw_dir / "rpw.xlsx")
    table = sheets["rpw_from_2016q2"]
    table.at[0, field] = "999" if field in refresh.NUMERIC_FIELDS else "changed"
    changes = refresh.compare(sheets, places.warehouse)
    assert changes["rows_revised"] == 1
    assert changes["revised_by_column"] == {field: 1}
    assert changes["revised_by_period"] == {table.at[0, "period"]: 1}


def test_missing_value_new_field_and_country_change(places):
    sheets = refresh.read(places.raw_dir / "rpw.xlsx")
    frame = sheets["rpw_from_2016q2"]
    frame.loc[0, "firm"] = None
    frame.loc[0, "extra field"] = "new"
    frame.at[1, "cc1 lcu amount"] = f"{float(frame.at[1, 'cc1 lcu amount']):.4f}"
    sheets["rpw_countries"].at[0, "Country name"] = "Changed"
    change = refresh.compare(sheets, places.warehouse)
    assert change["rows_revised"] == 1
    assert change["revised_by_column"] == {"firm": 1, "extra field": 1}
    assert change["country_changes"] == {
        "added": 0,
        "removed": 0,
        "revised": 1,
        "columns": {"Country name": 1},
    }


def test_duplicate_keys_are_rejected(places):
    sheets = refresh.read(places.raw_dir / "rpw.xlsx")
    frame = sheets["rpw_from_2016q2"]
    frame.loc[1, refresh.KEYS] = frame.loc[0, refresh.KEYS]
    with pytest.raises(refresh.Rejected, match="duplicate"):
        refresh.compare(sheets, places.warehouse)


def test_same_size_release_still_gets_a_digest_check(monkeypatch):
    class Reply:
        def __init__(self, status):
            self.status_code = status
            self.headers = {"Content-Length": "123"}

        def raise_for_status(self):
            assert self.status_code == 200

    current = "https://example.org/rpw_dataset_2011_2025_q3.xlsx"
    monkeypatch.setattr(
        refresh.requests, "head", lambda url, **kw: Reply(200 if url == current else 404)
    )
    assert refresh.look_for_release({"url": current, "bytes": 123}) == current
