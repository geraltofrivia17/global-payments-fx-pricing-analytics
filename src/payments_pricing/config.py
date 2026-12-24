"""Paths and logging shared by every pipeline step."""

from __future__ import annotations

import json
import logging
import os
import shutil
import sysconfig
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _path(variable: str, default: str) -> Path:
    value = Path(os.environ.get(variable, default))
    return value if value.is_absolute() else ROOT / value


DATA_DIR = _path("PAYMENTS_DATA_DIR", "data")
RAW_DIR = DATA_DIR / "raw"
WAREHOUSE = _path("PAYMENTS_WAREHOUSE", "warehouse/payments.duckdb")
MANIFEST = ROOT / "data" / "manifest.json"
RESULTS_DIR = ROOT / "reports" / "results"
POWERBI_DATA_DIR = ROOT / "powerbi" / "data"
DBT_DIR = ROOT / "dbt"

# Every random draw (bootstrap, weight simulation) starts from this seed.
SEED = 20251

# The quarter the results describe. `payments-pricing refresh` moves it when a release is accepted.
RELEASE = ROOT / "config" / "release.json"
HEADLINE_PERIOD = json.loads(RELEASE.read_text(encoding="utf-8"))["headline_period"]
HEADLINE_LABEL = f"{HEADLINE_PERIOD[:4]} Q{HEADLINE_PERIOD[5]}"


def dbt_command() -> str:
    """The dbt installed with this Python. Outside a virtual environment, Windows keeps it in a
    Scripts folder rather than beside python.exe."""
    found = shutil.which("dbt", path=sysconfig.get_path("scripts"))
    if not found:
        raise SystemExit(
            "dbt is not installed for this Python. Run: pip install -r requirements.lock -e ."
        )
    return found


def get_logger(name: str) -> logging.Logger:
    logging.basicConfig(
        level=os.environ.get("PAYMENTS_LOG_LEVEL", "INFO"),
        format="%(asctime)s %(levelname)s %(name)s | %(message)s",
        datefmt="%H:%M:%S",
    )
    return logging.getLogger(name)
