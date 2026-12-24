"""Builds a small synthetic source in the World Bank file layout, for tests and CI only.

Every provider, price and country mix here is invented. Nothing produced from it is a finding.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import xlsxwriter

COUNTRIES = {
    "GBR": ("United Kingdom", "..", "High income", "G8/G20", "GBP", 0.78, 120, 300),
    "DEU": ("Germany", "..", "High income", "G8/G20", "EUR", 0.92, 140, 345),
    "RUS": ("Russian Federation", "..", "High income", "G8/G20", "RUB", 85.0, 6300, 15500),
    "TUR": ("Türkiye", "Europe & Central Asia", "Upper middle income", "G20", "TRY", 39.0, 570, 1450),
    "IND": ("India", "South Asia", "Lower middle income", "G20", "INR", 84.0, 0, 0),
    "PHL": ("Philippines", "East Asia & Pacific", "Lower middle income", "..", "PHP", 57.0, 0, 0),
    "NGA": ("Nigeria", "Sub-Saharan Africa", "Lower middle income", "..", "NGN", 1500.0, 0, 0),
}  # fmt: skip
SENDERS, RECEIVERS = ["GBR", "DEU", "RUS", "TUR"], ["IND", "PHL", "NGA"]
PROVIDERS = [
    ("Alpha Transfer", "Money Transfer Operator"), ("ALPHA transfer ", "Money Transfer Operator"),
    ("Beta Bank", "Bank"), ("Gamma Remit", "Money Transfer Operator"),
    ("Delta Post", "Post Office"), ("Epsilon Pay", "Mobile Operator"),
    ("Zeta Bank", "Bank / Money Transfer Operator"),
]  # fmt: skip
PERIODS = ["2015_4Q", "2016_1Q"] + [f"{y}_{q}Q" for y in (2023, 2024) for q in (1, 2, 3, 4)]
PERIODS += ["2025_1Q", "2025_3Q"]
COMMON_HEAD = [
    "id", "period", "source_code", "source_name", "source_region", "source_income",
    "source_lending", "source_G8G20", "destination_code", "destination_name",
    "destination_region", "destination_income", "destination_lending", "destination_G8G20",
    "firm", "firm_type",
]  # fmt: skip
COSTS = [
    f"{tier} {name}"
    for tier in ("cc1", "cc2")
    for name in ("lcu amount", "denomination amount", "lcu code", "lcu fee", "lcu fx rate",
                 "fx margin", "total cost %")
]  # fmt: skip
OLD = COMMON_HEAD + ["product", "sending location", "speed actual"] + COSTS
OLD += [
    "inter lcu bank fx",
    "transparent",
    "note1",
    "note2",
    "coverage",
    "pick-up method",
    "date",
    "corridor",
]
NEW = COMMON_HEAD + ["payment instrument", "access point", "speed actual"] + COSTS
NEW += ["inter lcu bank fx", "transparent", "Standard Note", "note2", "receiving network coverage",
        "pickup location", "pickup method", "date", "corridor"]  # fmt: skip


def _row(
    rng: random.Random, number: int, period: str, s: str, d: str, firm: str, kind: str
) -> list:
    sc, dc = COUNTRIES[s], COUNTRIES[d]
    interbank = round(dc[5] / sc[5], 6)
    disclosed = rng.random() > 0.08
    margin = rng.uniform(0.2, 4.0)
    applied = round(interbank * (1 - margin / 100), 6) if disclosed else 1.0
    margin = round((interbank - applied) / interbank * 100, 2) if disclosed else 0.0
    costs = []
    for nominal, lcu in ((200.0, float(sc[6])), (500.0, float(sc[7]))):
        fee = round(rng.uniform(0, 0.12 if "Bank" in kind else 0.05) * lcu, 2)
        costs += [lcu, nominal, sc[4], fee, applied, margin, round(fee / lcu * 100 + margin, 2)]
    old = period < "2016_2Q"
    method = (
        ["Cash to cash", "Not available"]
        if old
        else rng.choice(
            [["Cash", "Agent"], ["Debit card", "Internet"], ["Bank account transfer", "Internet"]]
        )
    )
    tail = [interbank if disclosed else 1.0, "yes" if disclosed else "no", "", ""]
    tail += ["Nationwide", "Cash"] if old else ["High", "", rng.choice(["Cash", "Bank account"])]
    month = {"1": "Jan", "2": "May", "3": "Aug", "4": "Nov"}[period[5]]
    return (
        [number, period, s, *sc[:3], "..", sc[3], d, *dc[:3], "..", dc[3], firm, kind]
        + method + [rng.choice(["Same day", "Less than one hour", "3-5 days"])]
        + costs + tail + [f"12/{month}/{period[:4]}", s + d]
    )  # fmt: skip


def build(
    folder: Path, seed: int = 7, periods: list[str] = PERIODS, edit=None, new_header=NEW
) -> Path:
    """Write the three source files and a manifest; return the manifest path.

    `edit` may change the rows before they are written, to imitate a revised release.
    """
    rng = random.Random(seed)
    raw = folder / "raw"
    raw.mkdir(parents=True, exist_ok=True)
    rows = {"old": [], "new": []}
    number = 1000
    for period in periods:
        for s in SENDERS:
            for d in RECEIVERS:
                for firm, kind in PROVIDERS:
                    number += 1
                    rows["old" if period < "2016_2Q" else "new"].append(
                        _row(rng, number, period, s, d, firm, kind)
                    )
    if edit:
        edit(rows)
    book = xlsxwriter.Workbook(str(raw / "rpw.xlsx"))
    for name, header, body in (
        ("Dataset (up to Q1 2016)", OLD, rows["old"]),
        ("Dataset (from Q2 2016)", new_header, rows["new"]),
    ):
        sheet = book.add_worksheet(name)
        for i, values in enumerate([header, *body]):
            sheet.write_row(i, 0, values)
    sheet = book.add_worksheet("Countries")
    sheet.write_row(0, 0, ["World Bank Country and Lending Groups"])
    sheet.write_row(1, 0, ["ISO 3166-1 alpha-3 country code", "Country name", "Region",
                           "Income Group", "Lending category", "G8/G20"])  # fmt: skip
    for i, (code, c) in enumerate(COUNTRIES.items(), start=2):
        sheet.write_row(i, 0, [code, c[0], c[1], c[2], "..", c[3]])
    book.close()

    book = xlsxwriter.Workbook(str(raw / "inflows.xlsx"))
    sheet = book.add_worksheet("Inflows")
    sheet.write_row(0, 0, ["Remittance inflows (US$ million)", 2023, 2024])
    for i, (code, value) in enumerate({"IND": 900, "PHL": 400, "NGA": 200}.items(), start=1):
        sheet.write_row(i, 0, [COUNTRIES[code][0], value, value + 10])
    sheet.write_row(5, 0, ["Note: synthetic"])
    book.close()

    fx = [{"countryiso3code": c, "date": str(y), "value": v[5]}
          for c, v in COUNTRIES.items() for y in range(2015, 2026)]  # fmt: skip
    (raw / "wdi.json").write_text(json.dumps([{"pages": 1}, fx]), encoding="utf-8")

    entry = {"organisation": "Synthetic", "dataset": "Synthetic test fixture", "url": "none",
             "landing_page": "none", "sha256": None, "retrieved": "2026-01-01", "licence": "MIT"}  # fmt: skip
    manifest = folder / "manifest.json"
    manifest.write_text(json.dumps({
        "rpw": entry | {"file": "rpw.xlsx"},
        "flows_inward": entry | {"file": "inflows.xlsx"},
        "wdi_fx": entry | {"file": "wdi.json"},
    }), encoding="utf-8")  # fmt: skip
    return manifest
