import pytest

from payments_pricing import ingest


def test_altered_file_is_rejected(fixture_source):
    folder, _ = fixture_source
    entry = {"file": "wdi.json", "url": "none", "landing_page": "none", "sha256": "0" * 64}
    with pytest.raises(ingest.SourceError, match="does not match"):
        ingest.fetch(entry, folder / "raw")


def test_missing_column_is_reported_as_schema_drift():
    columns = list(ingest.EXPECTED_COLUMNS["rpw_from_2016q2"] - {"cc1 fx margin"})
    with pytest.raises(ingest.SourceError, match="cc1 fx margin"):
        ingest.check_columns("rpw_from_2016q2", columns)


def test_failed_download_explains_the_manual_route(tmp_path, monkeypatch):
    def refuse(*args, **kwargs):
        raise ingest.requests.ConnectionError("offline")

    monkeypatch.setattr(ingest.requests, "get", refuse)
    monkeypatch.setattr(ingest.time, "sleep", lambda _: None)
    entry = {
        "file": "x.xlsx",
        "url": "https://example.org",
        "landing_page": "LANDING",
        "sha256": None,
    }
    with pytest.raises(ingest.SourceError, match="by hand from LANDING"):
        ingest.fetch(entry, tmp_path)


def test_loading_twice_does_not_duplicate(fixture_source, tmp_path):
    folder, manifest = fixture_source
    path = tmp_path / "twice.duckdb"
    first = ingest.run(manifest, path, folder / "raw")
    assert ingest.run(manifest, path, folder / "raw") == first
    with ingest.duckdb.connect(str(path), read_only=True) as con:
        rows = con.execute("select count(*) from raw.rpw_from_2016q2").fetchone()[0]
    assert rows == first["rpw_from_2016q2"]


def test_flow_footnotes_are_dropped(fixture_source):
    folder, _ = fixture_source
    frame = ingest.read_flows(folder / "raw" / "inflows.xlsx")
    assert set(frame["country_name"]) == {"India", "Philippines", "Nigeria"}
    assert len(frame) == 6
