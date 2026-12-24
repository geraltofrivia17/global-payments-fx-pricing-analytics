"""The Power BI theme and the web page cannot import design.py, so check that they agree with it."""

import json
import re

from payments_pricing import design
from payments_pricing.config import ROOT


def contrast(a: str, b: str) -> float:
    def light(colour: str) -> float:
        parts = [int(colour[i : i + 2], 16) / 255 for i in (1, 3, 5)]
        parts = [p / 12.92 if p <= 0.04045 else ((p + 0.055) / 1.055) ** 2.4 for p in parts]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2]

    high, low = sorted((light(a), light(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_web_page_uses_the_shared_colours():
    page = (ROOT / "dashboard" / "template.html").read_text(encoding="utf-8")
    found = dict(re.findall(r"--([a-z-]+):(#[0-9A-F]{6})", page))
    expected = {"ink": design.NAVY, "text": design.TEXT, "muted": design.MUTED, "fee": design.FEE, "fx": design.FX, "amber": design.AMBER, "grey": design.GREY, "page": design.PAGE}  # fmt: skip
    assert {k: found[k] for k in expected} == expected


def test_power_bi_theme_uses_the_shared_colours():
    theme = json.loads((ROOT / "powerbi" / "build" / "theme.json").read_text(encoding="utf-8"))
    assert {design.NAVY, design.FEE, design.FX, design.AMBER, design.GREY} <= set(theme["dataColors"])  # fmt: skip


def test_chart_colours_stand_out_on_white():
    for ink in (design.FEE, design.FX, design.AMBER, design.GREY, design.BLUE_GREY, design.UK, design.GERMANY, design.OTHERS):  # fmt: skip
        assert contrast(ink, "#FFFFFF") >= 3


def test_text_is_readable():
    for ink in (design.NAVY, design.TEXT, design.MUTED, design.AMBER_TEXT):
        for paper in ("#FFFFFF", design.PAGE, design.AMBER_SOFT):
            assert contrast(ink, paper) >= 4.5
