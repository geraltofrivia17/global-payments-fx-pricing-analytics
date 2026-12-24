"""The survey holds prices. These checks stop the outputs from claiming what it cannot show."""

import json
import re
import zipfile

import pytest

from payments_pricing.config import ROOT

# Each pattern is a claim about customers, demand or profit that no price survey can support
UNSUPPORTED = [
    r"customers (do not|don't|are not|not) us(e|ing)",
    r"misled this way pays?",
    r"customers? (lost|lose|saved|overpa(y|id))",
    r"what customers (pay|paid)\b(?! on average)",
    r"proven demand|guaranteed saving",
    r"almost any weighting",
    r"real-time|live prices",
]
OFFICE = ["reports/Executive_Memo.docx", "reports/Decision_Summary.docx", "reports/Findings_Report.docx", "presentations/Management_Presentation.pptx", "excel/Payments_Pricing_Scenario_Model.xlsx"]  # fmt: skip


def text_of(path) -> str:
    if path.suffix in {".docx", ".pptx", ".xlsx"}:
        with zipfile.ZipFile(path) as z:
            parts = [z.read(n).decode("utf-8") for n in z.namelist() if n.endswith(".xml")]
        return re.sub(r"<[^>]+>", " ", re.sub(r"</(a:t|w:t|t)><", "</x><", " ".join(parts)))
    return path.read_text(encoding="utf-8")


def outputs():
    yield ROOT / "README.md"
    yield ROOT / "dashboard" / "template.html"
    yield from (ROOT / "docs").glob("*.md")
    yield from (ROOT / "src" / "payments_pricing").glob("*.py")
    yield from (ROOT / "powerbi" / "build").glob("*.py")
    yield from (ROOT / name for name in OFFICE)


@pytest.mark.parametrize("path", list(outputs()), ids=lambda p: p.name)
def test_no_claim_beyond_the_survey(path):
    text = text_of(path)
    if path.name == "decision_log.md":
        text = text.split("| 26 |")[0]  # Row 26 records the old wording on purpose
    found = [m.group(0) for p in UNSUPPORTED for m in re.finditer(p, text, re.I)]
    assert not found


def test_quoted_rates_match_the_results():
    """README and the web page quote a few results in plain text. They must follow a rebuild."""
    facts = json.loads((ROOT / "reports" / "results" / "facts.json").read_text("utf-8"))
    rate = {r["rule"]: f"{100 * r['hit_rate']:.1f}%" for r in facts["backtest"]["results"]["all"]}
    readme = text_of(ROOT / "README.md")
    g = facts["global"]["200"]
    for value in (
        f"{g['average']:.2f}%", f"{g['median']:.2f}%", rate["Customer affordability"], rate["Cost alone"],
        f"US${facts['fee_only_when_misled']['extra_usd']:.2f}", f"{facts['fee_only']['200']['pct_markets_fee_misleads']:.1f}%",
    ):  # fmt: skip
        assert value in readme
