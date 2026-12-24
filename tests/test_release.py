"""Checks on the distributed snapshot. No warehouse or download needed."""

import json
import re

import pytest

from payments_pricing.config import ROOT


def test_provider_denominator_and_benchmark_label():
    facts = json.loads((ROOT / "reports/results/facts.json").read_text("utf-8"))
    result = facts["fee_only"]["200"]
    assert (result["affected"], result["markets"]) == (102, 318)
    assert result["pct_markets_fee_misleads"] == round(
        100 * result["affected"] / result["markets"], 1
    )
    assert "102 of 318" in (ROOT / "README.md").read_text("utf-8")
    assert facts["scored_benchmark"]["200"] * 2 == pytest.approx(8.768826, abs=1e-6)
    measures = ROOT / "powerbi/GlobalPaymentsFX.SemanticModel/definition/tables/Key Measures.tmdl"
    assert " ≈ US$" in measures.read_text("utf-8")


def test_public_source_checks_are_summary_only():
    doc = (ROOT / "docs/reconciliation.md").read_text("utf-8")
    section = doc.split("## Source checks")[1].split("## ")[0]
    assert "8 of 8 checks passed" in section
    assert "|" not in section and "Published total %" not in doc
    assert "invented values" in (ROOT / "docs/methodology.md").read_text("utf-8")


def test_public_dashboard_coverage_and_minimum_group_size():
    page = (ROOT / "dashboard/index.html").read_text("utf-8")
    payload = json.loads(re.search(r"^const D = (.*);$", page, re.M).group(1))
    assert payload["coverage_200"] == 348
    assert all(row[10] >= 2 for row in payload["corridors"])
    assert all(row[7] >= 2 for row in payload["segments"])
    for amount in (200, 500):
        assert len({row[0] for row in payload["corridors"] if row[3] == amount}) == 345
    assert sum(map(len, payload["history"].values())) == 16426 - 121
