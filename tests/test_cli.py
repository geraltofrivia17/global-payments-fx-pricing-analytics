"""Common mistakes must end with one clear sentence."""

import os
import subprocess
import sys

import pytest

from payments_pricing.config import ROOT


def run(*arguments, **environment):
    return subprocess.run(
        [sys.executable, "-m", "payments_pricing.cli", *arguments],
        capture_output=True,
        text=True,
        encoding="utf-8",
        cwd=ROOT,
        env=os.environ | environment,
    )


def test_missing_warehouse_says_what_to_run(tmp_path):
    result = run("stats", PAYMENTS_WAREHOUSE=str(tmp_path / "none" / "x.duckdb"))
    assert result.returncode == 1
    assert "Run: payments-pricing all" in result.stderr and "Traceback" not in result.stderr


def test_missing_package_says_what_to_install(tmp_path):
    (tmp_path / "statsmodels.py").write_text(
        "raise ModuleNotFoundError('missing', name='statsmodels')", encoding="utf-8"
    )
    result = run("regression", PYTHONPATH=str(tmp_path))
    assert result.returncode == 1
    assert "statsmodels is not installed" in result.stderr and "Traceback" not in result.stderr


@pytest.mark.parametrize("arguments", [("refresh", "--file", "missing.xlsx"), ("no-such-step",)])
def test_wrong_input_fails_without_a_trace(arguments):
    result = run(*arguments)
    assert result.returncode != 0 and "Traceback" not in result.stderr
