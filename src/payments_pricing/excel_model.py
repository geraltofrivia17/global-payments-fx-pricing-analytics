"""Build excel/Payments_Pricing_Scenario_Model.xlsx: observed corridor prices plus a formula-driven model.

Observed values sit only on the Source Data sheet. Everything else is an input or a formula.
"""

from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

import openpyxl
import xlsxwriter
from xlsxwriter.utility import xl_rowcol_to_cell as cell

from .config import ROOT, get_logger
from .design import AMBER, FONT, GREY, LINE, MUTED, NAVY, SOFT, TEXT
from .design import FEE as BLUE
from .design import FX as TEAL
from .stats import query

log = get_logger("excel_model")
TARGET = ROOT / "excel" / "Payments_Pricing_Scenario_Model.xlsx"
USD, USD0, PCT, WHOLE = (
    '$#,##0.00;[Red]($#,##0.00);"-"',
    '$#,##0;[Red]($#,##0);"-"',
    "0.00%",
    "#,##0",
)

# (label, name, unit, conservative, base, optimistic, format, low, high, note)
INPUTS = [
    ("Current fee per transfer", "CurFee", "US$", 3.0, 3.0, 3.0, USD, 0, 50, "Price charged today"),
    ("Current FX margin", "CurFx", "% of amount", 0.02, 0.02, 0.02, PCT, -0.05, 0.25, "Gap to the interbank rate charged today"),
    ("Proposed fee per transfer", "NewFee", "US$", 2.0, 2.0, 2.0, USD, 0, 50, "Price under review"),
    ("Proposed FX margin", "NewFx", "% of amount", 0.01, 0.015, 0.015, PCT, -0.05, 0.25, "Margin under review"),
    ("Monthly transfers at the current price", "Volume", "transfers", 15000, 30000, 60000, WHOLE, 0, 10000000, "Not in the source data"),
    ("Change in transfers after the price change", "VolChange", "%", 0.0, 0.0, 0.10, PCT, -1, 5, "0% on purpose: a lower price does not guarantee more volume"),
    ("Processing cost per transfer", "ProcCost", "US$", 2.0, 1.5, 1.2, USD, 0, 50, "Payout partner, payment and support cost"),
    ("Variable cost", "VarCost", "% of amount", 0.007, 0.005, 0.004, PCT, 0, 0.25, "Card, fraud and liquidity cost"),
    ("Fixed monthly cost", "FixedCost", "US$", 80000, 60000, 50000, USD0, 0, 100000000, "Licences, staff and systems for the corridor"),
    ("New customers a month", "NewCust", "customers", 1000, 1000, 1500, WHOLE, 0, 10000000, "Only matters if acquisition cost is above zero"),
    ("Acquisition cost per new customer", "CAC", "US$", 0, 0, 0, USD, 0, 10000, "Set above zero to include marketing"),
]  # fmt: skip
LEFT = {"What it means", "How it is calculated", "Sheet", "Meaning", "Type"}
CASES = ["Conservative", "Base", "Optimistic"]


def observed():
    return query("""
        select c.corridor_name || ' | ' || f.amount_usd as lookup_key, c.corridor_name, c.sending_country,
            c.receiving_country, f.amount_usd, f.avg_total_cost_pct / 100 as average_cost, f.avg_fee_pct / 100 as fee,
            f.avg_fx_margin_pct / 100 as fx_margin, f.median_provider_cost_pct / 100 as typical_provider,
            f.best_three_cost_pct / 100 as best_three, f.provider_count, f.service_count
        from fct_corridor_summary f join dim_corridor c using (corridor_key) join dim_date d using (period_key)
        where d.is_headline_period and f.is_rankable order by c.corridor_name, f.amount_usd""")


class Book:
    """Workbook with the shared formats and page furniture."""

    def __init__(self, path, values=None):
        self.values = values or {}
        self.wb = xlsxwriter.Workbook(str(path))
        self.wb.set_properties({"title": "Payments pricing scenario model", "author": "Munesh Kumar", "comments": "Observed prices: World Bank, Remittance Prices Worldwide, 2025 Q3. All other inputs are illustrative."})  # fmt: skip
        self.wb.set_calc_mode("auto")
        self.cache = {}
        self.places = {}

    def f(self, **kw):
        base = {
            "font_name": FONT,
            "font_size": 10,
            "font_color": TEXT,
            "valign": "vcenter",
        } | kw
        key = tuple(sorted(base.items()))
        if key not in self.cache:
            self.cache[key] = self.wb.add_format(base)
        return self.cache[key]

    def sheet(self, name, title, intro, widths, colour=NAVY, landscape=True):
        ws = self.wb.add_worksheet(name)
        write = ws.write_formula

        def write_formula(*args):
            """Store the calculated value with each formula, so previewers show numbers too."""
            at = (args[0], 1) if isinstance(args[0], str) else (cell(args[0], args[1]), 2)
            rest = list(args[at[1] :])
            value = self.values.get((name, at[0]))
            return write(
                at[0], *rest[:2], rest[2] if len(rest) > 2 else "" if value is None else value
            )

        ws.write_formula = write_formula
        ws.hide_gridlines(2)
        ws.set_tab_color(colour)
        ws.set_column(0, 0, 2)
        for i, width in enumerate(widths, start=1):
            ws.set_column(i, i, width)
        ws.set_row(0, 32, self.f(bg_color=NAVY))
        ws.write(0, 1, title, self.f(bold=True, font_size=16, font_color="#FFFFFF", bg_color=NAVY))
        ws.write(1, 1, intro, self.f(font_color=MUTED, italic=True))
        if name != "Overview":
            ws.write_url(0, len(widths), "internal:'Overview'!A1", self.f(font_color="#FFFFFF", bg_color=NAVY, underline=1, align="right"), "Back to overview")  # fmt: skip
        if landscape:
            ws.set_landscape()
        ws.set_paper(9)
        ws.fit_to_pages(1, 0 if name in ("Source Data", "Data Dictionary") else 1)
        ws.set_margins(0.5, 0.5, 0.6, 0.6)
        ws.set_footer("&L&8World Bank RPW 2025 Q3; other inputs illustrative&R&8&A, page &P of &N")
        return ws

    def header(self, ws, row, labels, col=1):
        for i, label in enumerate(labels):
            ws.write(row, col + i, label, self.f(bold=True, font_color="#FFFFFF", bg_color=NAVY, text_wrap=True, align="left" if i == 0 or label in LEFT else "right"))  # fmt: skip


def source_sheet(b: Book, data):
    ws = b.sheet("Source Data", "Observed corridor prices, 2025 Q3", "Source: The World Bank, Remittance Prices Worldwide, http://remittanceprices.worldbank.org. Corridor averages only. Do not edit.", [42, 38, 24, 24, 14, 14, 9, 13, 18, 17, 12, 12], GREY)  # fmt: skip
    names = [
        "Lookup key",
        "Corridor",
        "Sent from",
        "Sent to",
        "Amount US$",
        "Average cost",
        "Fee",
        "FX margin",
        "Typical provider",
        "Three cheapest",
        "Providers",
        "Services",
    ]
    formats = [None, None, None, None, WHOLE, PCT, PCT, PCT, PCT, PCT, WHOLE, WHOLE]
    last = 3 + len(data)
    ws.add_table(3, 1, last, 12, {"name": "tblPrices", "style": "Table Style Light 1", "data": data.to_numpy().tolist(),
        "columns": [{"header": n, "format": b.f(num_format=f) if f else b.f()} for n, f in zip(names, formats, strict=True)]})  # fmt: skip
    ws.freeze_panes(4, 2)
    ws.repeat_rows(3)
    for i, name in enumerate(
        [
            "Key",
            "Corridor",
            "From",
            "To",
            "Amount",
            "Average",
            "Fee",
            "Fx",
            "Typical",
            "BestThree",
            "Providers",
            "Services",
        ],
        start=1,
    ):
        b.wb.define_name(f"src{name}", f"='Source Data'!${chr(65 + i)}$5:${chr(65 + i)}${last + 1}")
    corridors = sorted(data["corridor_name"].unique())
    ws.write(3, 14, "Corridor list", b.f(bold=True))
    ws.write_column(4, 14, corridors, b.f())
    ws.set_column(14, 14, 38, None, {"hidden": True})
    b.wb.define_name("CorridorList", f"='Source Data'!$O$5:$O${4 + len(corridors)}")
    senders = sorted(data["sending_country"].unique())
    return corridors, senders


def assumptions_sheet(b: Book):
    ws = b.sheet("Assumptions", "Assumptions", "Yellow cells are yours to change. Every value here is illustrative: none comes from a real company.", [42, 14, 15, 15, 15, 15, 12, 52], AMBER)  # fmt: skip
    inp = {
        "font_color": "#0000FF",
        "bg_color": "#FFF8DC",
        "border": 1,
        "border_color": "#E5D9A8",
        "locked": False,
    }
    ws.write("B4", "Scenario in use", b.f(bold=True))
    ws.write("C4", "Base", b.f(**inp, bold=True))
    ws.data_validation(
        "C4",
        {
            "validate": "list",
            "source": CASES,
            "error_title": "Scenario",
            "error_message": "Choose a scenario from the list.",
        },
    )
    b.wb.define_name("Scenario", "=Assumptions!$C$4")
    b.header(ws, 5, ["Input", "Unit", *CASES, "In use", "Check", "What it means"])
    for r, (label, name, unit, *values, fmt, low, high, note) in enumerate(INPUTS, start=6):
        ws.write(r, 1, label, b.f())
        ws.write(r, 2, unit, b.f(font_color=MUTED, align="right"))
        for c, value in enumerate(values, start=3):
            ws.write(r, c, value, b.f(**inp, num_format=fmt))
            ws.data_validation(r, c, r, c, {"validate": "decimal", "criteria": "between", "minimum": low, "maximum": high, "error_title": label[:32], "error_message": f"Enter a number between {low} and {high}."})  # fmt: skip
        row = r + 1
        ws.write_formula(
            r,
            6,
            f'=IF(INDEX(D{row}:F{row},MATCH(Scenario,$D$6:$F$6,0))="","Missing",INDEX(D{row}:F{row},MATCH(Scenario,$D$6:$F$6,0)))',
            b.f(num_format=fmt, bold=True),
        )
        ws.write_formula(
            r,
            7,
            f'=IF(AND(ISNUMBER(G{row}),G{row}>={low},G{row}<={high}),"OK","Check")',
            b.f(align="right"),
        )
        ws.write(r, 8, note, b.f(font_color=MUTED, indent=1))
        b.wb.define_name(name, f"=Assumptions!$G${row}")
    last = 6 + len(INPUTS)
    ws.write(last + 1, 1, "All inputs valid", b.f(bold=True))
    ws.write_formula(last + 1, 2, f'=IF(AND(COUNTIF(H7:H{last},"OK")={len(INPUTS)},ISNUMBER(Amount),Amount>0,CurFee<=Amount,NewFee<=Amount),"Yes","No")', b.f(bold=True, align="right"))  # fmt: skip
    b.wb.define_name("InputsOK", f"=Assumptions!$C${last + 2}")
    ws.conditional_format(
        6,
        7,
        last - 1,
        7,
        {
            "type": "cell",
            "criteria": "==",
            "value": '"Check"',
            "format": b.wb.add_format({"bg_color": "#F9D9D6", "font_color": "#9C1C12"}),
        },
    )
    ws.conditional_format(
        last + 1,
        2,
        last + 1,
        2,
        {
            "type": "cell",
            "criteria": "==",
            "value": '"No"',
            "format": b.wb.add_format({"bg_color": "#F9D9D6", "font_color": "#9C1C12"}),
        },
    )
    ws.freeze_panes(6, 2)
    return ws


def corridor_sheet(b: Book, corridors, senders):
    ws = b.sheet("Corridor Selection", "Corridor selection", "Choose a corridor and amount. Figures are from the 2025 Q3 survey. The rankings average four surveys, so theirs differ a little.", [40, 24, 16, 16, 16, 16], BLUE)  # fmt: skip
    inp = {
        "font_color": "#0000FF",
        "bg_color": "#FFF8DC",
        "border": 1,
        "border_color": "#E5D9A8",
        "locked": False,
    }
    ws.write("B4", "Corridor", b.f(bold=True))
    ws.merge_range("C4:D4", "Germany to China", b.f(**inp))
    ws.data_validation(
        "C4",
        {
            "validate": "list",
            "source": "=CorridorList",
            "error_title": "Corridor",
            "error_message": "Choose a corridor from the list.",
        },
    )
    ws.write("B5", "Amount sent (US$)", b.f(bold=True))
    ws.write("C5", 200, b.f(**inp, num_format=WHOLE, align="left"))
    ws.data_validation(
        "C5",
        {
            "validate": "list",
            "source": [200, 500],
            "error_title": "Amount",
            "error_message": "The survey covers US$200 and US$500 only.",
        },
    )
    b.wb.define_name("Corridor", "='Corridor Selection'!$C$4")
    b.wb.define_name("Amount", "='Corridor Selection'!$C$5")
    ws.write("B6", "Row found in Source Data", b.f())
    ws.write_formula(
        "C6", '=IFERROR(MATCH(Corridor&" | "&Amount,srcKey,0),"Not observed")', b.f(align="left")
    )
    b.wb.define_name("SrcRow", "='Corridor Selection'!$C$6")
    b.header(ws, 7, ["Observed in this corridor", "% of amount", "US$ per transfer"])
    for r, (label, name, short) in enumerate([
        ("Average across services", "srcAverage", "ObsAverage"), ("  of which fee", "srcFee", "ObsFee"), ("  of which FX margin", "srcFx", "ObsFx"),
        ("Typical (median) provider", "srcTypical", "ObsTypical"), ("Average of three cheapest providers", "srcBestThree", "ObsBest")], start=8):  # fmt: skip
        ws.write(r, 1, label, b.f())
        ws.write_formula(
            r, 2, f'=IFERROR(INDEX({name},SrcRow),"n/a")', b.f(num_format=PCT, align="right")
        )
        ws.write_formula(
            r, 3, f'=IFERROR(C{r + 1}*Amount,"n/a")', b.f(num_format=USD, align="right")
        )
        b.wb.define_name(short, f"='Corridor Selection'!$C${r + 1}")
    ws.write("B14", "Providers observed", b.f())
    ws.write_formula(
        "C14", '=IFERROR(INDEX(srcProviders,SrcRow),"n/a")', b.f(num_format=WHOLE, align="right")
    )
    ws.write("B15", "Services priced", b.f())
    ws.write_formula(
        "C15", '=IFERROR(INDEX(srcServices,SrcRow),"n/a")', b.f(num_format=WHOLE, align="right")
    )
    ws.write("B16", "Potential saving: typical to three cheapest", b.f(bold=True))
    ws.write_formula(
        "C16", '=IFERROR(ObsTypical-ObsBest,"n/a")', b.f(num_format=PCT, align="right", bold=True)
    )
    ws.write_formula(
        "D16", '=IFERROR(C16*Amount,"n/a")', b.f(num_format=USD, align="right", bold=True)
    )
    ws.write("B17", "Cross-check of the average with XLOOKUP", b.f(font_color=MUTED))
    data = b.prices
    match = data[(data["corridor_name"] == "Germany to China") & (data["amount_usd"] == 200)][
        "average_cost"
    ].iloc[0]
    ws.write_formula("C17", '=_xlfn.XLOOKUP(Corridor&" | "&Amount,srcKey,srcAverage,"n/a",0)', b.f(num_format=PCT, align="right", font_color=MUTED), match)  # fmt: skip

    ws.write("B20", "Compare sending countries", b.f(bold=True, font_size=12, font_color=NAVY))
    b.header(ws, 20, ["Sent from", "Corridors", "Average cost", "Services", "Widest saving gap"])
    picks = [
        s
        for s in (
            "United Kingdom",
            "Germany",
            "France",
            "Italy",
            "Spain",
            "United States",
            "Canada",
            "Thailand",
        )
        if s in senders
    ]
    for r, sender in enumerate(picks, start=21):
        row = r + 1
        ws.write(r, 1, sender, b.f(**inp))
        ws.data_validation(
            r,
            1,
            r,
            1,
            {
                "validate": "any",
                "input_title": "Sending country",
                "input_message": "Type any sending country on the Source Data sheet.",
            },
        )
        ws.write_formula(r, 2, f"=COUNTIFS(srcFrom,B{row},srcAmount,Amount)", b.f(num_format=WHOLE))
        ws.write_formula(
            r,
            3,
            f'=IF(C{row}=0,"n/a",SUMIFS(srcAverage,srcFrom,B{row},srcAmount,Amount)/C{row})',
            b.f(num_format=PCT, align="right"),
        )
        ws.write_formula(
            r, 4, f"=SUMIFS(srcServices,srcFrom,B{row},srcAmount,Amount)", b.f(num_format=WHOLE)
        )
        ws.write_formula(
            r,
            5,
            f'=IF(C{row}=0,"n/a",SUMPRODUCT(MAX((srcFrom=B{row})*(srcAmount=Amount)*(srcTypical-srcBestThree))))',
            b.f(num_format=PCT, align="right"),
        )
    chart = b.wb.add_chart({"type": "column"})
    end = 21 + len(picks)
    chart.add_series({"categories": ["Corridor Selection", 21, 1, end - 1, 1], "values": ["Corridor Selection", 21, 3, end - 1, 3], "fill": {"color": BLUE}, "gap": 60, "data_labels": {"value": True, "num_format": "0.0%", "font": {"size": 9, "name": FONT}}})  # fmt: skip
    style(chart, "Average corridor cost by sending country (observed)", axis_format="0%")
    ws.insert_chart(
        "F4",
        chart,
        {
            "x_offset": 10,
            "x_scale": 1.0,
            "y_scale": 1.05,
            "description": "Average corridor cost by sending country",
        },
    )
    ws.set_column(8, 12, 9)


def style(chart, title, axis_format=None, legend=False, x=None, y=None):
    font = {"name": FONT, "size": 9, "color": "#44546A"}
    chart.set_title(
        {"name": title, "name_font": {"name": FONT, "size": 11, "color": NAVY}, "overlay": False}
    )
    chart.set_legend({"position": "bottom", "font": font} if legend else {"none": True})
    chart.set_y_axis(
        {
            "num_format": axis_format,
            "num_font": font,
            "major_gridlines": {"visible": True, "line": {"color": "#E8EDF3"}},
            "line": {"none": True},
            "name": y,
            "name_font": font,
        }
    )
    chart.set_x_axis(
        {
            "num_font": font,
            "line": {"color": LINE},
            "label_position": "low",
            "name": x,
            "name_font": font,
        }
    )
    chart.set_chartarea({"border": {"color": LINE}})


MODEL = [  # label, current formula, proposed formula, format, note
    ("CUSTOMER", None, None, None, ""),
    ("Fee per transfer", "=CurFee", "=NewFee", USD, "Input"),
    ("FX margin per transfer", "=Amount*CurFx", "=Amount*NewFx", USD, "Amount x FX margin"),
    ("Customer cost per transfer", "={c}6+{c}7", "={c}6+{c}7", USD, "Fee + FX margin. Also the illustrative gross pricing revenue"),
    ("Customer cost, % of amount", "={c}8/Amount", "={c}8/Amount", PCT, "Customer cost / amount"),
    ("Gap to the typical observed provider", '=IFERROR(ObsTypical-{c}9,"n/a")', '=IFERROR(ObsTypical-{c}9,"n/a")', PCT, "Positive: cheaper than the typical provider in 2025 Q3"),
    ("Gap to the three cheapest", '=IFERROR(ObsBest-{c}9,"n/a")', '=IFERROR(ObsBest-{c}9,"n/a")', PCT, "Positive: cheaper than the three cheapest providers"),
    ("UNIT ECONOMICS (ILLUSTRATIVE)", None, None, None, ""),
    ("Variable cost per transfer", "=ProcCost+Amount*VarCost", "=ProcCost+Amount*VarCost", USD, "Processing cost + amount x variable cost"),
    ("Contribution per transfer", "={c}8-{c}13", "={c}8-{c}13", USD, "Customer cost - variable cost"),
    ("Contribution, % of price", '=IF({c}8=0,"n/a",{c}14/{c}8)', '=IF({c}8=0,"n/a",{c}14/{c}8)', "0.0%", "Contribution / customer cost"),
    ("MONTHLY RESULT (ILLUSTRATIVE)", None, None, None, ""),
    ("Transfers a month", "=Volume", "=Volume*(1+VolChange)", WHOLE, "Assumed volume; no demand response is predicted"),
    ("Gross pricing revenue", "={c}8*{c}17", "={c}8*{c}17", USD0, "Customer cost x transfers"),
    ("Variable cost", "={c}13*{c}17", "={c}13*{c}17", USD0, "Variable cost x transfers"),
    ("Contribution", "={c}18-{c}19", "={c}18-{c}19", USD0, "Revenue - variable cost"),
    ("Fixed and acquisition cost", "=FixedCost+NewCust*CAC", "=FixedCost+NewCust*CAC", USD0, "Fixed cost + new customers x acquisition cost"),
    ("Operating contribution", "={c}20-{c}21", "={c}20-{c}21", USD0, "Not any company's profit"),
    ("Break-even transfers a month", '=IF({c}14>0,ROUNDUP(ROUND({c}21/{c}14,6),0),"No break-even")', '=IF({c}14>0,ROUNDUP(ROUND({c}21/{c}14,6),0),"No break-even")', WHOLE, "Fixed and acquisition cost / contribution per transfer"),
]  # fmt: skip


def guard(formula: str) -> str:
    return f'=IF(InputsOK="Yes",{formula[1:]},"Check inputs")'


def model_sheet(b: Book):
    ws = b.sheet("Pricing Model", "Pricing model", "Current price against the proposed price for the corridor and scenario in use. Formulas only.", [50, 20, 20, 18, 64], BLUE)  # fmt: skip
    ws.write_formula(
        "B3", '=Corridor&", US$"&Amount&", "&Scenario&" scenario"', b.f(bold=True, font_color=BLUE)
    )
    b.header(ws, 3, ["Line", "Current price", "Proposed price", "Change", "How it is calculated"])
    for r, (label, current, proposed, fmt, note) in enumerate(MODEL, start=4):
        row = r + 1
        if current is None:
            for c in range(1, 6):
                ws.write(
                    r, c, label if c == 1 else "", b.f(bold=True, bg_color=SOFT, font_color=NAVY)
                )
            continue
        strong = label in (
            "Customer cost per transfer",
            "Contribution per transfer",
            "Operating contribution",
        )
        ws.write(r, 1, label, b.f(bold=strong))
        for c, formula in (("C", current), ("D", proposed)):
            ws.write_formula(
                f"{c}{row}",
                guard(formula.format(c=c)),
                b.f(
                    num_format=fmt,
                    bold=strong,
                    align="right",
                    top=1 if strong else 0,
                    top_color=LINE,
                ),
            )
        ws.write_formula(
            f"E{row}",
            f'=IF(AND(ISNUMBER(C{row}),ISNUMBER(D{row})),D{row}-C{row},"n/a")',
            b.f(num_format=fmt, align="right"),
        )
        ws.write(r, 5, note, b.f(font_color=MUTED, indent=1))
    b.header(ws, 24, ["What the change means", "Result"])
    results = [
        ("Saving per transfer for the customer", "=C8-D8", USD, "Potential, not realised"),
        ("Change in price", "=IF(C8=0,0,D8/C8-1)", "0.0%", "Proposed / current - 1"),
        ("Extra transfers needed to keep today's contribution", '=IF(OR(D14<=0,C20<=0),"Not possible",C20/D14-C17)', WHOLE, "Current contribution / proposed contribution per transfer - current transfers"),
        ("  as a share of today's volume", '=IF(OR(D14<=0,C20<=0),"Not possible",C20/D14/C17-1)', "0.0%", "The hurdle a price cut must clear. It is not a forecast"),
    ]  # fmt: skip
    for r, (label, formula, fmt, note) in enumerate(results, start=25):
        ws.write(r, 1, label, b.f(bold=True))
        ws.write_formula(r, 2, guard(formula), b.f(num_format=fmt, align="right", bold=True))
        ws.write(r, 5, note, b.f(font_color=MUTED, indent=1))
    ws.freeze_panes(4, 2)


def valid_column(column: str) -> str:
    """A test that every input of one scenario is filled in and inside its range."""
    first, last = 7, 6 + len(INPUTS)
    parts = [f"COUNT(Assumptions!{column}{first}:{column}{last})={len(INPUTS)}"]
    for row, (*_, low, high, _note) in enumerate(INPUTS, start=first):
        parts += [f"Assumptions!{column}{row}>={low}", f"Assumptions!{column}{row}<={high}"]
    return ",".join(parts)


def comparison_sheet(b: Book):
    ws = b.sheet(
        "Scenario Comparison",
        "Scenario comparison",
        "All three scenarios side by side, whichever is in use. Proposed price.",
        [44, 18, 18, 18, 30],
        BLUE,
    )
    ws.write_formula("B3", '=Corridor&", US$"&Amount', b.f(bold=True, font_color=BLUE))
    b.header(ws, 3, ["Illustrative result at the proposed price", *CASES])
    a = {name: 7 + i for i, (_, name, *_rest) in enumerate(INPUTS)}
    lines = [
        ("Customer cost per transfer", "=Assumptions!{s}{NewFee}+Amount*Assumptions!{s}{NewFx}", USD),
        ("Customer cost, % of amount", "={t}5/Amount", PCT),
        ("Variable cost per transfer", "=Assumptions!{s}{ProcCost}+Amount*Assumptions!{s}{VarCost}", USD),
        ("Contribution per transfer", "={t}5-{t}7", USD),
        ("Transfers a month", "=Assumptions!{s}{Volume}*(1+Assumptions!{s}{VolChange})", WHOLE),
        ("Monthly contribution", "={t}8*{t}9", USD0),
        ("Fixed and acquisition cost", "=Assumptions!{s}{FixedCost}+Assumptions!{s}{NewCust}*Assumptions!{s}{CAC}", USD0),
        ("Operating contribution", "={t}10-{t}11", USD0),
        ("Break-even transfers a month", '=IF({t}8>0,ROUNDUP(ROUND({t}11/{t}8,6),0),"No break-even")', WHOLE),
        ("Operating contribution at the current price", "=(Assumptions!{s}{CurFee}+Amount*Assumptions!{s}{CurFx}-{t}7)*Assumptions!{s}{Volume}-{t}11", USD0),
        ("Change from the current price", "={t}12-{t}14", USD0),
    ]  # fmt: skip
    for r, (label, formula, fmt) in enumerate(lines, start=4):
        strong = label == "Operating contribution"
        ws.write(r, 1, label, b.f(bold=strong))
        for i in range(3):
            text = formula.format(s="DEF"[i], t="CDE"[i], **a)
            ws.write_formula(
                r,
                2 + i,
                f'=IF(AND(ISNUMBER(Amount),Amount>0,{valid_column("DEF"[i])}),{text[1:]},"Check inputs")',
                b.f(num_format=fmt, align="right", bold=strong),
            )
    chart = b.wb.add_chart({"type": "column"})
    for label, row, colour in (("Current price", 13, GREY), ("Proposed price", 11, AMBER)):
        chart.add_series({"name": label, "categories": ["Scenario Comparison", 3, 2, 3, 4], "values": ["Scenario Comparison", row, 2, row, 4], "fill": {"color": colour}, "gap": 80, "data_labels": {"value": True, "num_format": "$#,##0", "font": {"size": 9, "name": FONT}}})  # fmt: skip
    style(chart, "Illustrative monthly operating contribution", "$#,##0", legend=True)
    ws.insert_chart(
        "B18",
        chart,
        {
            "x_scale": 1.45,
            "y_scale": 1.1,
            "description": "Operating contribution by scenario, current and proposed price",
        },
    )


def sensitivity_sheet(b: Book):
    ws = b.sheet("Sensitivity Analysis", "Sensitivity analysis", "Scenario in use. Change the first value and step of each axis (yellow) to explore.", [32] + [13] * 8, BLUE)  # fmt: skip
    inp = {"font_color": "#0000FF", "bg_color": "#FFF8DC", "border": 1, "border_color": "#E5D9A8"}
    ws.write("B4", "Fee: first value", b.f())
    ws.write("C4", 0, b.f(**inp, num_format=USD))
    ws.write("D4", "Fee: step", b.f())
    ws.write("E4", 1, b.f(**inp, num_format=USD))
    ws.write("B5", "FX margin: first", b.f())
    ws.write("C5", 0.005, b.f(**inp, num_format=PCT))
    ws.write("D5", "FX: step", b.f())
    ws.write("E5", 0.005, b.f(**inp, num_format=PCT))
    for c in ("C4", "E4", "C5", "E5"):
        ws.data_validation(
            c, {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 50}
        )
    blocks = [
        ("Operating contribution a month (illustrative)", 6, "=(({fee}+Amount*{fx})-(ProcCost+Amount*VarCost))*Volume*(1+VolChange)-FixedCost-NewCust*CAC", USD0),
        ("Customer cost, % of amount", 18, "=({fee}+Amount*{fx})/Amount", PCT),
    ]  # fmt: skip
    for title, top, formula, fmt in blocks:
        ws.write(top, 1, title, b.f(bold=True, font_size=12, font_color=NAVY))
        ws.write(top + 1, 1, "Fee (down), FX margin (across)", b.f(bold=True, bg_color=SOFT))
        for c in range(7):
            ws.write_formula(
                top + 1, 2 + c, f"=$C$5+{c}*$E$5", b.f(num_format=PCT, bold=True, bg_color=SOFT)
            )
        for r in range(7):
            ws.write_formula(
                top + 2 + r,
                1,
                f"=$C$4+{r}*$E$4",
                b.f(num_format="$#,##0.00", bold=True, bg_color=SOFT),
            )
            for c in range(7):
                text = formula.format(
                    fee=cell(top + 2 + r, 1, False, True), fx=cell(top + 1, 2 + c, True, False)
                )
                ws.write_formula(
                    top + 2 + r, 2 + c, guard(text), b.f(num_format=fmt, align="right")
                )
    ws.conditional_format(
        8,
        2,
        14,
        8,
        {
            "type": "3_color_scale",
            "min_color": "#F3C9A5",
            "mid_type": "num",
            "mid_value": 0,
            "mid_color": "#FFFFFF",
            "max_color": "#A9C6E4",
        },
    )
    ws.conditional_format(
        20, 2, 26, 8, {"type": "2_color_scale", "min_color": "#FFFFFF", "max_color": "#F3C9A5"}
    )
    ws.write(
        16,
        1,
        "Blue covers its costs, orange does not. Volume is held constant across the grid.",
        b.f(font_color=MUTED, italic=True),
    )
    ws.write_formula(28, 1, '=IFERROR("Typical observed provider in this corridor: "&TEXT(ObsTypical,"0.00%")&". Three cheapest: "&TEXT(ObsBest,"0.00%")&".","No observed price for this corridor and amount.")', b.f(font_color=MUTED, italic=True))  # fmt: skip


def breakeven_sheet(b: Book):
    ws = b.sheet(
        "Break-even Analysis",
        "Break-even analysis",
        "How many transfers a month the proposed price needs. Scenario in use.",
        [24, 18, 18, 18, 22, 22],
        BLUE,
    )
    ws.write("B4", "Volume step", b.f())
    ws.write(
        "C4",
        10000,
        b.f(
            font_color="#0000FF",
            bg_color="#FFF8DC",
            border=1,
            border_color="#E5D9A8",
            num_format=WHOLE,
        ),
    )
    ws.data_validation(
        "C4", {"validate": "decimal", "criteria": "between", "minimum": 1, "maximum": 1000000}
    )
    ws.write("B5", "Break-even, current price", b.f())
    ws.write_formula("C5", "='Pricing Model'!C23", b.f(num_format=WHOLE, bold=True, align="right"))
    ws.write("B6", "Break-even, proposed price", b.f())
    ws.write_formula("C6", "='Pricing Model'!D23", b.f(num_format=WHOLE, bold=True, align="right"))
    b.header(
        ws,
        7,
        [
            "Transfers a month",
            "Revenue",
            "Variable cost",
            "Fixed cost",
            "Operating contribution, proposed",
            "Operating contribution, current",
        ],
    )
    for i in range(13):
        row = 9 + i
        ws.write_formula(f"B{row}", f"={i}*$C$4", b.f(num_format=WHOLE))
        ws.write_formula(
            f"C{row}", guard(f"=B{row}*'Pricing Model'!$D$8"), b.f(num_format=USD0, align="right")
        )
        ws.write_formula(
            f"D{row}", guard(f"=B{row}*'Pricing Model'!$D$13"), b.f(num_format=USD0, align="right")
        )
        ws.write_formula(
            f"E{row}", guard("='Pricing Model'!$D$21"), b.f(num_format=USD0, align="right")
        )
        ws.write_formula(
            f"F{row}",
            guard(f"=C{row}-D{row}-E{row}"),
            b.f(num_format=USD0, align="right", bold=True),
        )
        ws.write_formula(
            f"G{row}",
            guard(f"=B{row}*'Pricing Model'!$C$14-E{row}"),
            b.f(num_format=USD0, align="right"),
        )
    chart = b.wb.add_chart({"type": "scatter", "subtype": "straight"})
    for name, col, colour in (("Proposed price", 5, AMBER), ("Current price", 6, GREY)):
        chart.add_series(
            {
                "name": name,
                "categories": ["Break-even Analysis", 8, 1, 20, 1],
                "values": ["Break-even Analysis", 8, col, 20, col],
                "line": {"color": colour, "width": 2},
            }
        )
    style(
        chart,
        "Illustrative operating contribution by monthly transfers",
        "$#,##0",
        legend=True,
        x="Transfers a month",
    )
    ws.insert_chart(
        "B24",
        chart,
        {
            "x_scale": 1.5,
            "y_scale": 1.1,
            "description": "Operating contribution against monthly transfers",
        },
    )


# Strategy, change in fee (US$), in FX margin, in processing, fixed and acquisition cost
STRATEGIES = [
    ("Today", 0.0, 0.0, 0.0, 0.0, 0.0),
    ("Cut the fee", -1.0, 0.0, 0.0, 0.0, 0.0),
    ("Cut the FX margin", 0.0, -0.005, 0.0, 0.0, 0.0),
    ("Cut both", -1.0, -0.005, 0.0, 0.0, 0.0),
    ("Zero fee, wider margin", -3.0, 0.01, 0.0, 0.0, 0.0),
    ("Cheaper processing", 0.0, 0.0, -0.2, 0.0, 0.0),
    ("Cut both, paid for by savings", -1.0, -0.005, -0.2, -0.2, 0.0),
]
ELASTICITIES = [0, -0.5, -1, -1.5, -2, -3]


def strategies_sheet(b: Book):
    """Price and cost levers side by side, with an assumed demand response kept apart from the rest."""
    ws = b.sheet("Pricing Strategies", "Pricing strategies", "Each row changes today's price or costs. Yellow cells are yours to change. All results are illustrative.", [32, 15, 15, 15, 17, 15, 17, 15, 17, 17, 19], BLUE)  # fmt: skip
    inp = {"font_color": "#0000FF", "bg_color": "#FFF8DC", "border": 1, "border_color": "#E5D9A8"}
    n = len(STRATEGIES)
    ws.write_formula("B3", '=Corridor&", US$"&Amount&", "&Scenario&" scenario"', b.f(bold=True, font_color=BLUE))  # fmt: skip
    b.header(ws, 4, ["1. Levers", "Fee, US$", "FX margin, pts", "Processing cost", "Fixed cost", "Acquisition cost"])  # fmt: skip
    first = 6
    for i, (name, *moves) in enumerate(STRATEGIES):
        ws.write(first - 1 + i, 1, name, b.f(bold=i == 0))
        for c, (value, fmt, low, high) in enumerate(
            zip(moves, ("+$0.00;-$0.00;-", "+0.00%;-0.00%;-", "+0%;-0%;-", "+0%;-0%;-", "+0%;-0%;-"), (-50, -0.25, -1, -1, -1), (50, 0.25, 5, 5, 5), strict=True), start=2,
        ):  # fmt: skip
            if i == 0:
                ws.write(first - 1, c, 0, b.f(num_format=fmt, align="right"))
                continue
            ws.write(first - 1 + i, c, value, b.f(**inp, num_format=fmt))
            ws.data_validation(first - 1 + i, c, first - 1 + i, c, {"validate": "decimal", "criteria": "between", "minimum": low, "maximum": high, "error_title": name[:32], "error_message": f"Enter a number between {low} and {high}."})  # fmt: skip
    top = first + n + 2  # header row (1-based) of the results block
    b.header(ws, top - 1, ["2. Result if volume does not change", "Price to customer", "% of amount", "Price falls by", "Pricing revenue", "Contribution per transfer", "Operating contribution", "Break-even transfers", "Extra volume to match today", "Elasticity needed"])  # fmt: skip
    today = top + 1
    for i in range(n):
        r, lever = today + i, first + i
        acquisition = f"NewCust*CAC*(1+G{lever})"
        fixed = f"(FixedCost*(1+F{lever})+{acquisition})"
        cells = [
            ("C", f"=(CurFee+C{lever})+Amount*(CurFx+D{lever})", USD),
            ("D", f"=C{r}/Amount", PCT),
            ("E", f"=C${today}-C{r}", USD),
            ("F", f"=C{r}*Volume", USD0),
            ("G", f"=C{r}-ProcCost*(1+E{lever})-Amount*VarCost", USD),
            ("H", f"=G{r}*Volume-{fixed}", USD0),
            ("I", f'=IF(G{r}>0,ROUNDUP(ROUND({fixed}/G{r},6),0),"No break-even")', WHOLE),
            ("J", f'=IF(OR(G{r}<=0,Volume=0,H${today}+{fixed}<=0),"Not possible",(H${today}+{fixed})/G{r}/Volume-1)', "+0%;-0%;0%"),
            ("K", f'=IF(ABS(C{r}-C${today})<0.000001,"Price unchanged",IF(OR(NOT(ISNUMBER(J{r})),C{r}<=0),"Not possible",IF((J{r}<=0)*(C{r}<C${today}),"None needed",LN(1+J{r})/LN(C{r}/C${today}))))', "0.00"),
        ]  # fmt: skip
        ws.write_formula(f"B{r}", f"=B{lever}", b.f(bold=i == 0))
        for column, formula, fmt in cells:
            ws.write_formula(f"{column}{r}", guard(formula), b.f(num_format=fmt, align="right", bold=column == "H"))  # fmt: skip
    note = today + n
    ws.write(note - 1, 1, "Elasticity needed: ln(volume ratio) / ln(price ratio), the constant elasticity at which the row earns the same as today. It is a requirement under these assumptions, not an estimate of customer behaviour.", b.f(font_color=MUTED, italic=True))  # fmt: skip
    grid = note + 2
    ws.write(grid - 1, 1, "3. WHAT IF: operating contribution under an assumed price elasticity", b.f(bold=True, font_size=12, font_color=AMBER))  # fmt: skip
    ws.write(grid, 1, "ASSUMED, not estimated. The survey records prices and no volumes, so nobody's real demand response can be calculated from it.", b.f(font_color=AMBER, italic=True))  # fmt: skip
    b.header(ws, grid + 1, ["Assumed elasticity", *[""] * len(ELASTICITIES)])
    for c, value in enumerate(ELASTICITIES, start=2):
        ws.write(grid + 1, c, value, b.f(**inp, num_format="0.0", bold=True, align="right"))
        ws.data_validation(grid + 1, c, grid + 1, c, {"validate": "decimal", "criteria": "between", "minimum": -10, "maximum": 0, "error_title": "Assumed elasticity", "error_message": "Enter a number between -10 and 0."})  # fmt: skip
    for i in range(n):
        r, result, lever = grid + 3 + i, today + i, first + i
        ws.write_formula(f"B{r}", f"=B{lever}", b.f(bold=i == 0))
        for c in range(len(ELASTICITIES)):
            column = chr(ord("C") + c)
            ws.write_formula(f"{column}{r}", guard(f'=IF(C{result}<=0,"n/a",$G{result}*Volume*(C{result}/C${today})^{column}${grid + 2}-(FixedCost*(1+F{lever})+NewCust*CAC*(1+G{lever})))'.replace(f"(C{result}/C${today})", f"($C{result}/$C${today})").replace(f"IF(C{result}", f"IF($C{result}")), b.f(num_format=USD0, align="right"))  # fmt: skip
    ws.conditional_format(grid + 2, 2, grid + 1 + n, 1 + len(ELASTICITIES), {"type": "cell", "criteria": ">=", "value": f"$H${today}", "format": b.wb.add_format({"bg_color": "#D9E7F5"})})  # fmt: skip
    ws.write(grid + 2 + n, 1, "Blue earns at least as much as today. A real elasticity would need the company's own volumes before and after a price change, or a controlled test.", b.f(font_color=MUTED, italic=True))  # fmt: skip
    b.places["strategies"] = {"first": today, "grid": grid + 3, "rows": n}


def drivers_sheet(b: Book):
    """One assumption moved at a time, at the proposed price: which one matters most?"""
    ws = b.sheet("Assumption Drivers", "Which assumption matters most", "Proposed price, scenario in use. Each row moves one assumption and leaves the rest alone.", [40, 16, 20, 20, 20, 20], BLUE)  # fmt: skip
    inp = {"font_color": "#0000FF", "bg_color": "#FFF8DC", "border": 1, "border_color": "#E5D9A8"}
    ws.write("B4", "Move each assumption by", b.f())
    ws.write("C4", 0.2, b.f(**inp, num_format="0%"))
    ws.data_validation("C4", {"validate": "decimal", "criteria": "between", "minimum": 0.01, "maximum": 1})  # fmt: skip
    ws.write("B5", "Acquisition cost: move by, US$", b.f())
    ws.write("C5", 5, b.f(**inp, num_format=USD))
    ws.data_validation("C5", {"validate": "decimal", "criteria": "between", "minimum": 0, "maximum": 1000})  # fmt: skip
    b.header(ws, 6, ["Operating contribution a month (illustrative)", "Value in use", "Assumption lower", "Assumption higher", "Change if lower", "Change if higher"])  # fmt: skip
    whole = "((NewFee+Amount*NewFx)-(ProcCost+Amount*VarCost))*Volume*(1+VolChange)-FixedCost-NewCust*CAC"  # fmt: skip
    for r, (label, name, fmt) in enumerate(
        [("Proposed fee", "NewFee", USD), ("Proposed FX margin", "NewFx", PCT), ("Monthly transfers", "Volume", WHOLE), ("Fixed monthly cost", "FixedCost", USD0),
         ("Processing cost", "ProcCost", USD), ("Variable cost", "VarCost", PCT), ("Acquisition cost per new customer", "CAC", USD)], start=8,
    ):  # fmt: skip
        ws.write(f"B{r}", label, b.f())
        ws.write_formula(f"C{r}", f"={name}", b.f(num_format=fmt, align="right"))
        low, high = ("MAX(0,CAC-$C$5)", "(CAC+$C$5)") if name == "CAC" else (f"({name}*(1-$C$4))", f"({name}*(1+$C$4))")  # fmt: skip
        for column, moved in (("D", low), ("E", high)):
            ws.write_formula(f"{column}{r}", guard("=" + whole.replace(name, moved)), b.f(num_format=USD0, align="right"))  # fmt: skip
        for column, source in (("F", "D"), ("G", "E")):
            ws.write_formula(f"{column}{r}", guard(f"={source}{r}-({whole})"), b.f(num_format=USD0, align="right"))  # fmt: skip
    chart = b.wb.add_chart({"type": "bar"})
    for name, column, colour in (("Assumption lower", 5, GREY), ("Assumption higher", 6, AMBER)):  # fmt: skip
        chart.add_series({"name": name, "categories": ["Assumption Drivers", 7, 1, 13, 1], "values": ["Assumption Drivers", 7, column, 13, column], "fill": {"color": colour}, "gap": 60, "overlap": 100})  # fmt: skip
    style(chart, "Change in monthly operating contribution (illustrative)", legend=True)
    chart.set_x_axis({"num_format": "$#,##0", "num_font": {"name": FONT, "size": 9}, "major_gridlines": {"visible": True, "line": {"color": "#E8EDF3"}}})  # fmt: skip
    chart.set_y_axis({"reverse": True, "label_position": "low", "num_font": {"name": FONT, "size": 9}, "major_gridlines": {"visible": False}})  # fmt: skip
    ws.insert_chart("B17", chart, {"x_scale": 1.6, "y_scale": 1.15, "description": "Effect of moving one assumption at a time"})  # fmt: skip


def summary_sheet(b: Book):
    ws = b.sheet(
        "Management Summary",
        "Management summary",
        "Updates with the corridor, amount and scenario in use.",
        [46, 20, 20, 46],
        TEAL,
    )
    ws.write_formula(
        "B4",
        '=Corridor&", US$"&Amount&", "&Scenario&" scenario"',
        b.f(bold=True, font_size=12, font_color=BLUE),
    )
    big = b.f(text_wrap=True, valign="top", font_size=11)
    texts = [
        '=IFERROR("Observed in 2025 Q3: the average service costs "&TEXT(ObsAverage,"0.00%")&" of the amount sent. A typical provider charges "&TEXT(ObsTypical,"0.00%")&" and the three cheapest average "&TEXT(ObsBest,"0.00%")&".","This corridor and amount were not observed in 2025 Q3.")',
        '=IF(InputsOK<>"Yes","Some inputs are missing or out of range. See the Check column on the Assumptions sheet.","Proposed price: "&TEXT(\'Pricing Model\'!D9,"0.00%")&" of the amount, "&IF(\'Pricing Model\'!D8<=\'Pricing Model\'!C8,"US$"&TEXT(\'Pricing Model\'!C26,"0.00")&" a transfer less than today.","US$"&TEXT(-\'Pricing Model\'!C26,"0.00")&" a transfer more than today."))',
        '=IF(InputsOK<>"Yes","",IF(ISNUMBER(\'Pricing Model\'!C28),IF(\'Pricing Model\'!C28>0,"To keep today\'s contribution, volume would have to rise by "&TEXT(\'Pricing Model\'!C29,"0%")&" ("&TEXT(\'Pricing Model\'!C28,"#,##0")&" more transfers a month). Nothing in the data shows that it would.","The proposed price keeps today\'s contribution without extra volume."),IF(\'Pricing Model\'!D14<=0,"At the proposed price a transfer earns nothing above its variable cost, so more volume would not help.","Today\'s transfers add no contribution, so there is none to keep.")))',
    ]  # fmt: skip
    for r, text in zip((5, 7, 9), texts, strict=True):
        ws.merge_range(r, 1, r, 4, "", big)
        ws.write_formula(r, 1, text, big)
        ws.set_row(r, 34)
    b.header(ws, 11, ["Illustrative key figures", "Current price", "Proposed price"])
    for r, (label, row, fmt) in enumerate(
        [
            ("Customer cost per transfer", 8, USD),
            ("Contribution per transfer", 14, USD),
            ("Transfers a month", 17, WHOLE),
            ("Operating contribution a month", 22, USD0),
            ("Break-even transfers a month", 23, WHOLE),
        ],
        start=12,
    ):
        ws.write(r, 1, label, b.f())
        for c, col in ((2, "C"), (3, "D")):
            ws.write_formula(
                r,
                c,
                f"='Pricing Model'!{col}{row}",
                b.f(num_format=fmt, align="right", bold=label.startswith("Operating")),
            )
    ws.write("B20", "Read this with care", b.f(bold=True, font_color=NAVY))
    for r, line in enumerate(
        (
            "Observed prices are survey quotes, not completed transfers.",
            "Costs and volumes are assumptions. The result is not any company's profit.",
            "Savings are potential. No customer behaviour was observed.",
            "Demand, licences, compliance cost and payout partners must be checked before any decision.",
        ),
        start=20,
    ):
        ws.write(r, 1, "•  " + line, b.f())


def text_sheets(b: Book, overview, instructions, dictionary):
    overview.write(
        "B4", "What this workbook answers", b.f(bold=True, font_size=12, font_color=NAVY)
    )
    for r, line in enumerate(
        (
            "What does it cost to send money in a chosen corridor, and how much of that is the exchange rate?",
            "How does a proposed price compare with providers observed in the market?",
            "How much volume would a price cut need to pay for itself?",
        ),
        start=4,
    ):
        overview.write(r, 1, "•  " + line, b.f())
    overview.write("B9", "Sheets", b.f(bold=True, font_size=12, font_color=NAVY))
    sheets = [
        ("Instructions", "How to use the model in five steps"),
        ("Assumptions", "Illustrative inputs for three scenarios"),
        ("Corridor Selection", "Pick a corridor; see observed prices"),
        ("Pricing Model", "Current against proposed price"),
        ("Scenario Comparison", "Conservative, base and optimistic side by side"),
        ("Pricing Strategies", "Price and cost levers, with an assumed demand response"),
        ("Sensitivity Analysis", "Fee and FX margin grids"),
        ("Assumption Drivers", "Which single assumption moves the result most"),
        ("Break-even Analysis", "Transfers needed to cover cost"),
        ("Management Summary", "One-page reading of the result"),
        ("Data Dictionary", "What each field means"),
        ("Source Data", "Observed corridor prices, 2025 Q3"),
    ]
    for r, (name, what) in enumerate(sheets, start=9):
        overview.write_url(r, 1, f"internal:'{name}'!A1", b.f(font_color=BLUE, underline=1), name)
        overview.write(r, 2, what, b.f())
    overview.write("B23", "In use now", b.f(bold=True, font_size=12, font_color=NAVY))
    for r, (label, formula) in enumerate(
        [
            ("Corridor", "=Corridor"),
            ("Amount (US$)", "=Amount"),
            ("Scenario", "=Scenario"),
            ("Inputs valid", "=InputsOK"),
        ],
        start=23,
    ):
        overview.write(r, 1, label, b.f())
        overview.write_formula(r, 2, formula, b.f(bold=True, align="left"))
    overview.write("B29", "Colour key", b.f(bold=True, font_size=12, font_color=NAVY))
    overview.write(
        "B30",
        "Yellow cell, blue text",
        b.f(font_color="#0000FF", bg_color="#FFF8DC", border=1, border_color="#E5D9A8"),
    )
    overview.write("C30", "An assumption you can change", b.f())
    overview.write("B31", "Dark text", b.f())
    overview.write("C31", "A formula. Leave as is", b.f())
    overview.write("B33", "Business scenario: hypothetical. Observed prices: The World Bank, Remittance Prices Worldwide. Not endorsed by the World Bank or any provider.", b.f(font_color=MUTED, italic=True))  # fmt: skip

    steps = [
        "Corridor Selection: choose a corridor and US$200 or US$500 from the lists.",
        "Assumptions: choose the scenario in use, then edit the yellow cells. The Check column flags anything out of range.",
        "Pricing Model: read current against proposed price, line by line.",
        "Pricing Strategies, Sensitivity Analysis, Assumption Drivers and Break-even Analysis: test prices, costs and volumes.",
        "Management Summary: print or copy the one-page result.",
    ]
    for r, step in enumerate(steps, start=3):
        instructions.write(r, 1, r - 2, b.f(bold=True, font_color=BLUE, align="center"))
        instructions.write(r, 2, step, b.f(text_wrap=True))
        instructions.set_row(r, 22)
    instructions.write("C10", "Good to know", b.f(bold=True, font_color=NAVY))
    notes = [
        "Percentages are stored as percentages: type 1.5% or 0.015.",
        "'n/a' means the corridor was not observed at that amount. 'Check inputs' means an assumption is out of range.",
        "'No break-even' means a transfer earns nothing above its variable cost at that price, so no volume is enough.",
        "The change in transfers is 0% by default. Raising it is your assumption, not a finding.",
        "One cross-check on Corridor Selection uses XLOOKUP and needs Excel 2021 or Microsoft 365. Nothing depends on it.",
    ]
    for r, note in enumerate(notes, start=10):
        instructions.write(r, 2, "•  " + note, b.f(text_wrap=True))
        instructions.set_row(r, 18)

    b.header(dictionary, 3, ["Field", "Sheet", "Meaning", "Type"])
    rows = [
        (
            "Average cost",
            "Source Data",
            "Simple average of total cost across surveyed services in the corridor, as a share of the amount sent",
            "Observed",
        ),
        ("Fee", "Source Data", "Average explicit fee as a share of the amount sent", "Observed"),
        (
            "FX margin",
            "Source Data",
            "Average of (interbank rate - customer rate) / interbank rate",
            "Observed",
        ),
        ("Typical provider", "Source Data", "Median of each provider's cheapest offer", "Observed"),
        ("Three cheapest", "Source Data", "Average of the three cheapest providers", "Observed"),
        ("Providers", "Source Data", "Number of providers surveyed. Not market share", "Observed"),
    ]
    rows += [
        (label, "Assumptions", f"{note}. Unit: {unit}", "Illustrative")
        for label, _n, unit, *_v, note in INPUTS
    ]
    rows += [
        (label, "Pricing Model", note, "Calculated")
        for label, current, _p, _f, note in MODEL
        if current
    ]
    for r, values in enumerate(rows, start=4):
        for c, value in enumerate(values, start=1):
            dictionary.write(r, c, value, b.f(text_wrap=True, valign="top"))


def calculated_values(path: Path) -> dict:
    """Recalculate a copy with LibreOffice and read the results. Empty when it is not installed."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        log.warning("LibreOffice not found: open the workbook in Excel once to calculate it")
        return {}
    with tempfile.TemporaryDirectory() as folder:
        subprocess.run(
            [
                soffice,
                "--headless",
                "--convert-to",
                "xlsx:Calc MS Excel 2007 XML",
                "--outdir",
                folder,
                str(path),
            ],
            check=True,
            capture_output=True,
            timeout=180,
        )
        book = openpyxl.load_workbook(Path(folder) / path.name, data_only=True)
        return {
            (ws.title, c.coordinate): c.value
            for ws in book
            for row in ws.iter_rows()
            for c in row
            if c.value is not None
        }


def run() -> int:
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    data = observed()
    build(data, {})
    if values := calculated_values(TARGET):
        build(data, values)
    log.info("wrote %s (%s observed rows)", TARGET.name, len(data))
    return len(data)


def build(data, values: dict) -> None:
    b = Book(TARGET, values)
    b.prices = data
    overview = b.sheet(
        "Overview",
        "Payments pricing scenario model",
        "Observed corridor prices from the World Bank survey, with an illustrative pricing model on top.",
        [34, 60, 20],
    )
    instructions = b.sheet(
        "Instructions",
        "Instructions",
        "Five steps from a corridor to a one-page summary.",
        [5, 110, 18],
    )
    assumptions_sheet(b)
    placeholder = {}
    # Sheets are added in reading order; Source Data comes last but its names are used earlier
    corridors, senders = (
        sorted(data["corridor_name"].unique()),
        sorted(data["sending_country"].unique()),
    )
    corridor_sheet(b, corridors, senders)
    model_sheet(b)
    comparison_sheet(b)
    strategies_sheet(b)
    sensitivity_sheet(b)
    drivers_sheet(b)
    breakeven_sheet(b)
    summary_sheet(b)
    placeholder["dictionary"] = b.sheet("Data Dictionary", "Data dictionary", "Observed means measured by the survey. Illustrative means assumed here.", [40, 18, 78, 13], GREY)  # fmt: skip
    source_sheet(b, data)
    text_sheets(b, overview, instructions, placeholder["dictionary"])
    overview.activate()
    b.wb.close()


if __name__ == "__main__":
    run()
