"""Builds the warehouse once per test run from the synthetic fixture."""

import os
import subprocess
import sys
from pathlib import Path

import duckdb
import pytest

sys.path.insert(0, str(Path(__file__).parent))

import synthetic_source  # noqa: E402

from payments_pricing import ingest  # noqa: E402
from payments_pricing.config import DBT_DIR  # noqa: E402


@pytest.fixture(scope="session")
def fixture_source(tmp_path_factory):
    folder = tmp_path_factory.mktemp("source")
    return folder, synthetic_source.build(folder)


@pytest.fixture(scope="session")
def warehouse(fixture_source, tmp_path_factory):
    folder, manifest = fixture_source
    path = tmp_path_factory.mktemp("warehouse") / "test.duckdb"
    ingest.run(manifest, path, folder / "raw")
    target = tmp_path_factory.mktemp("target")
    result = subprocess.run(
        [str(Path(sys.executable).parent / "dbt"), "build", "--profiles-dir", ".",
         "--vars", "{full_source: false, min_providers: 3}", "--target-path", str(target)],
        cwd=DBT_DIR, env=os.environ | {"PAYMENTS_WAREHOUSE": str(path)},
        capture_output=True, text=True,
    )  # fmt: skip
    assert result.returncode == 0, result.stdout[-4000:]
    with duckdb.connect(str(path), read_only=True) as con:
        con.execute("set search_path = 'marts,intermediate,staging,seeds'")
        yield con
