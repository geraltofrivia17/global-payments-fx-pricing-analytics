"""Common mistakes must end with one clear sentence."""

import os
import subprocess
import sys

import pytest

from payments_pricing.config import ROOT, dbt_command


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


def test_dbt_is_found_when_it_is_not_beside_python(monkeypatch, tmp_path):
    """Windows without a virtual environment: python.exe is one folder above its scripts."""
    name = "dbt.exe" if os.name == "nt" else "dbt"
    scripts = tmp_path / "Scripts"
    scripts.mkdir()
    (scripts / name).touch(mode=0o755)
    monkeypatch.setattr(sys, "executable", str(tmp_path / "python.exe"))
    monkeypatch.setattr("sysconfig.get_path", lambda _: str(scripts))
    assert os.path.normcase(dbt_command()) == os.path.normcase(scripts / name)


def test_missing_dbt_says_what_to_install(monkeypatch, tmp_path):
    monkeypatch.setattr("sysconfig.get_path", lambda _: str(tmp_path))
    with pytest.raises(SystemExit, match="pip install"):
        dbt_command()
