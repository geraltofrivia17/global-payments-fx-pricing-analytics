"""Write the management memo, slide deck and findings report from reports/results/facts.json."""

from __future__ import annotations

import datetime as dt
import json
import logging
import math
import re
import shutil
import subprocess

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor as SlideColour
from pptx.enum.chart import (
    XL_CHART_TYPE,
    XL_LABEL_POSITION,
    XL_LEGEND_POSITION,
    XL_MARKER_STYLE,
    XL_TICK_LABEL_POSITION,
)
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR
from pptx.oxml.ns import qn as qn_slide
from pptx.util import Inches
from pptx.util import Pt as SlidePt

from . import design
from .config import RESULTS_DIR, ROOT, get_logger
from .design import FONT, NAVY, SOURCE, bare

log = get_logger("documents")
REPORTS, SLIDES, CHARTS = ROOT / "reports", ROOT / "presentations", ROOT / "assets" / "charts"
INK, TEXT, MUTED, FEE, FX, AMBER, AMBER_TEXT, AMBER_SOFT, GREY, LINE, SOFT = (
    bare(c)
    for c in (NAVY, design.TEXT, design.MUTED, design.FEE, design.FX, design.AMBER, design.AMBER_TEXT, design.AMBER_SOFT, design.GREY, design.LINE, design.SOFT)
)  # fmt: skip


class Facts(dict):
    """facts.json with the handful of lookups the text needs."""

    def region(self, name):
        return next(r for r in self["shrunken_amounts"] if r["receiving_region"] == name)

    def market(self, name):
        return next(r for r in self["focus_markets"] if r["focus_market"] == name)

    def paired(self, name):
        return self["statistics"]["paired_comparisons"][name]

    def rule(self, name, part="all"):
        """Share of a rule's picks that were still open a year later, in percent."""
        rate = next(r["hit_rate"] for r in self["backtest"]["results"][part] if r["rule"] == name)
        return math.floor(100 * rate + 0.5)  # Whole percent, halves up, so text and charts agree

    def exact(self, name, part="all"):
        """The same share to one decimal, for two rules that round close together."""
        rate = next(r["hit_rate"] for r in self["backtest"]["results"][part] if r["rule"] == name)
        return f"{100 * rate:.1f}%"

    def corridor(self, name):
        return next(
            r for r in self["shortlist"] + self["uk_shortlist"] if r["corridor_name"] == name
        )


def minus(text):
    """Typographic minus sign in front of numbers."""
    text = re.sub(r"^[+-](?=0\.0+$)", "", str(text))  # No sign on a zero
    return re.sub(r"(?<![\w\d])-(?=\d)", "\u2212", text)


def ci(values, digits=1):
    return f"{values[0]:.{digits}f} to {values[1]:.{digits}f}"


# ------------------------------------------------------------------ charts for the report
def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    path = CHARTS / f"{name}.png"
    fig.savefig(path, dpi=180, bbox_inches="tight", facecolor="white", metadata={"Software": None})
    plt.close(fig)
    return path


def axes(width=7.2, height=3.0):
    logging.getLogger("matplotlib.font_manager").setLevel(logging.ERROR)
    plt.rcParams.update({"font.family": [FONT, "Selawik", "Open Sans", "DejaVu Sans"], "font.size": 9, "text.color": f"#{TEXT}", "axes.labelcolor": f"#{MUTED}", "xtick.color": f"#{MUTED}", "ytick.color": f"#{MUTED}"})  # fmt: skip
    fig, ax = plt.subplots(figsize=(width, height))
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color("#B9C5D3")
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    return fig, ax


def charts(f: Facts) -> dict:
    out = {}
    dates = [dt.datetime.fromtimestamp(t["quarter_start"] / 1000, dt.UTC) if isinstance(t["quarter_start"], (int, float)) else dt.datetime.fromisoformat(t["quarter_start"]) for t in f["trend"]]  # fmt: skip
    fig, ax = axes()
    ax.grid(axis="y", color="#E8EDF3")
    for key, colour, label in (
        ("average", INK, "Total"),
        ("fee", FEE, "Fee"),
        ("fx", FX, "FX margin"),
    ):
        values = [t[key] for t in f["trend"]]
        ax.plot(dates, values, color=f"#{colour}", linewidth=2)
        ax.annotate(
            f"{label} {values[-1]:.1f}%",
            (dates[-1], values[-1]),
            xytext=(6, -3),
            textcoords="offset points",
            color=f"#{INK}",
        )
    ax.set_ylim(0, 10)
    ax.set_ylabel("% of amount sent")
    out["trend"] = save(fig, "cost_trend")

    rows = [r for r in f["shrunken_amounts"] if r["receiving_region"] != "All regions"]
    rows.sort(key=lambda r: r["published_pct"])
    fig, ax = axes(height=3.1)
    for i, r in enumerate(rows):
        ax.plot(
            [r["like_for_like_pct"], r["published_pct"]],
            [i, i],
            color="#C5CFDB",
            linewidth=2,
            zorder=1,
        )
        ax.text(
            max(r["published_pct"], r["like_for_like_pct"]) + 0.12,
            i,
            f"{r['published_pct']:.1f}",
            va="center",
            color=f"#{INK}",
        )
        ax.text(
            min(r["published_pct"], r["like_for_like_pct"]) - 0.12,
            i,
            f"{r['like_for_like_pct']:.1f}",
            va="center",
            ha="right",
            color=f"#{INK}",
        )
    ax.scatter(
        [r["published_pct"] for r in rows],
        range(len(rows)),
        color=f"#{GREY}",
        s=52,
        zorder=2,
        label="Published average",
    )
    ax.scatter(
        [r["like_for_like_pct"] for r in rows],
        range(len(rows)),
        color=f"#{FEE}",
        s=52,
        zorder=3,
        label="Amount really worth about US$200",
    )
    ax.set_yticks(range(len(rows)), [r["receiving_region"] for r in rows])
    ax.set_xlim(3.5, 9.5)
    ax.set_xlabel("Average cost, % of amount sent (axis starts at 3.5%)")
    ax.legend(loc="lower right", frameon=False)
    out["regions"] = save(fig, "regions_like_for_like")

    coefficients = f["regression"]["service_models"]["models"]["total"]["coefficients"]
    names = {"bank": "Bank (against money transfer operator)", "bank_mto": "Bank and operator partnership", "mobile_operator": "Mobile operator", "takes_two_days_or_more": "Takes two days or more", "received_in_cash": "Received in cash", "paid_in_cash": "Paid in cash", "paid_by_card": "Paid by card", "received_in_mobile_wallet": "Received in mobile wallet", "post_office": "Post office", "started_online": "Started online"}  # fmt: skip
    items = sorted(((names[k], v) for k, v in coefficients.items()), key=lambda i: i[1]["estimate"])
    fig, ax = axes(height=3.6)
    ax.axvline(0, color="#B9C5D3")
    for i, (_, v) in enumerate(items):
        colour = f"#{FEE}" if v["ci95_two_way"][0] * v["ci95_two_way"][1] > 0 else f"#{GREY}"
        ax.plot(v["ci95_two_way"], [i, i], color=colour, linewidth=2)
        ax.scatter(v["estimate"], i, color=colour, s=44, zorder=3)
    ax.set_yticks(range(len(items)), [n for n, _ in items])
    ax.set_xlabel("Points of cost, with 95% interval. Grey: no clear difference")
    out["regression"] = save(fig, "what_goes_with_higher_cost")

    trend = f["regression"]["same_service_trend"]
    when = [int(p[:4]) + (int(p[5]) - 1) / 4 for p in trend["periods"]]
    fig, ax = axes(height=2.8)
    ax.grid(axis="y", color="#E8EDF3")
    for key, tone, label in (
        ("plain_path", GREY, "All surveyed services"),
        ("path", FEE, "Same services only"),
    ):
        values = trend["total"][key]
        ax.plot(when, values, color=f"#{tone}", linewidth=2)
        ax.annotate(minus(f"{label} {values[-1]:.1f}"), (when[-1], values[-1]), xytext=(6, -3), textcoords="offset points", color=f"#{INK}")  # fmt: skip
    ax.set_ylabel("Points since 2016 Q2")
    ax.set_yticks(
        [0, -0.5, -1, -1.5, -2], ["0", "\u22120.5", "\u22121.0", "\u22121.5", "\u22122.0"]
    )
    out["same_service"] = save(fig, "same_service_trend")

    rules = ["Customer affordability", "Cost alone", "Customer gap alone", "Evidence-led", "Equal weights", "Price spread alone", "Chance"]  # fmt: skip
    fig, ax = axes(height=2.7)
    shown = rules[::-1]
    ax.barh(shown, [f.rule(r) for r in shown], height=0.6, color=[f"#{AMBER}" if r == "Evidence-led" else f"#{GREY}" if r == "Chance" else f"#{FEE}" if r == "Cost alone" else design.BLUE_GREY for r in shown])  # fmt: skip
    for i, r in enumerate(shown):
        ax.text(f.rule(r) + 1, i, f"{f.rule(r):.0f}%", va="center", color=f"#{INK}")
    ax.set_xlim(0, 100)
    ax.set_xlabel("Share of picked corridors still open a year later, 2015 to 2024")
    out["backtest"] = save(fig, "backtest")

    rows = sorted(f["shortlist"], key=lambda r: r["random_weight_top20_share"])
    fig, ax = axes(height=3.4)
    colours = [f"#{FEE}" if r["route"] == "Room to undercut" else design.BLUE_GREY for r in rows]
    ax.barh(
        [r["corridor_name"] for r in rows],
        [100 * r["random_weight_top20_share"] for r in rows],
        color=colours,
        height=0.6,
    )
    for i, r in enumerate(rows):
        ax.text(
            100 * r["random_weight_top20_share"] + 1,
            i,
            f"{100 * r['random_weight_top20_share']:.0f}%",
            va="center",
            color=f"#{INK}",
        )
    ax.set_xlim(0, 105)
    ax.set_xlabel("Share of 5,000 random weightings that rank the corridor in the top 20")
    handles = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (f"#{FEE}", design.BLUE_GREY)]
    ax.legend(
        handles,
        ["Room to undercut", "Cheap options already exist"],
        loc="lower right",
        frameon=True,
        facecolor="white",
        edgecolor="white",
    )
    out["shortlist"] = save(fig, "shortlist_robustness")
    return out


# ------------------------------------------------------------------ Word helpers
def document(title, subtitle, author_line):
    d = Document()
    section = d.sections[0]
    section.page_width, section.page_height = Cm(21), Cm(29.7)
    section.left_margin = section.right_margin = Cm(2.2)
    section.top_margin = section.bottom_margin = Cm(2)
    d.core_properties.author, d.core_properties.title = "Munesh Kumar", title
    d.core_properties.comments = ""
    d.core_properties.language = "en-GB"
    for language in d.styles.element.iter(qn("w:lang")):
        language.set(qn("w:val"), "en-GB")
    d.core_properties.created = d.core_properties.modified = dt.datetime.now(dt.UTC)
    for name, size, colour, before, after in (
        ("Normal", 10.5, TEXT, 0, 6),
        ("Title", 20, INK, 0, 2),
        ("Heading 1", 14, INK, 14, 4),
        ("Heading 2", 11.5, INK, 10, 2),
        ("List Bullet", 10.5, TEXT, 0, 3),
        ("List Number", 10.5, TEXT, 0, 3),
        ("Caption", 9, MUTED, 2, 8),
        ("Footer", 8, MUTED, 0, 0),
    ):
        style = d.styles[name]
        style.font.name, style.font.size, style.font.color.rgb = (
            FONT,
            Pt(size),
            RGBColor.from_string(colour),
        )
        style.font.italic = False
        style.font.bold = name in ("Title", "Heading 1", "Heading 2")
        fonts = style.element.get_or_add_rPr().get_or_add_rFonts()
        for attribute in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
            fonts.attrib.pop(qn(attribute), None)
        fonts.set(qn("w:eastAsia"), FONT)
        fonts.set(qn("w:hAnsi"), FONT)
        style.paragraph_format.space_before, style.paragraph_format.space_after = (
            Pt(before),
            Pt(after),
        )
        style.paragraph_format.line_spacing = 1.05
        style.paragraph_format.keep_with_next = name.startswith("Heading")
    title_borders = d.styles["Title"].element.pPr.find(qn("w:pBdr"))
    if title_borders is not None:
        d.styles["Title"].element.pPr.remove(title_borders)
    d.add_paragraph(title, style="Title")
    for line, colour in ((subtitle, MUTED), (author_line, MUTED)):
        if line:
            run = d.add_paragraph().add_run(line)
            run.font.color.rgb, run.font.size = RGBColor.from_string(colour), Pt(10)
    footer = section.footer.paragraphs[0]
    run = footer.add_run(SOURCE + ". Not endorsed by the World Bank. Page ")
    run.font.size, run.font.color.rgb = Pt(8), RGBColor.from_string(MUTED)
    number = footer.add_run()
    number.font.size, number.font.color.rgb = Pt(8), RGBColor.from_string(MUTED)
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        element = OxmlElement("w:fldChar" if kind else "w:instrText")
        if kind:
            element.set(qn("w:fldCharType"), kind)
        else:
            element.text = text
        number._r.append(element)
    return d


def paragraph(d, text, style=None):
    """**double asterisks** mark bold."""
    p = d.add_paragraph(style=style)
    for i, part in enumerate(minus(text).split("**")):
        p.add_run(part).bold = bool(i % 2) or None
    return p


def grid(d, header, rows, widths, size=9.5):
    t = d.add_table(rows=1, cols=len(header))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    for column, width in zip(t.columns, widths, strict=True):
        column.width = Cm(width)
    for r, values in enumerate([header, *rows]):
        cells = t.rows[0].cells if r == 0 else t.add_row().cells
        for c, value in enumerate(values):
            cells[c].width = Cm(widths[c])
            p = cells[c].paragraphs[0]
            p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(2)
            numeric = (
                r and str(value)[:1] in "-+−0123456789U" and any(ch.isdigit() for ch in str(value))
            )
            if c and (numeric or r == 0):
                p.alignment = (
                    WD_ALIGN_PARAGRAPH.RIGHT
                    if all(str(row[c])[:1] in "-+−0123456789U" for row in rows)
                    else WD_ALIGN_PARAGRAPH.LEFT
                )
            run = p.add_run(minus(value))
            run.font.size, run.bold = Pt(size), r == 0 or None
            properties = cells[c]._tc.get_or_add_tcPr()
            borders = OxmlElement("w:tcBorders")
            bottom = OxmlElement("w:bottom")
            for k, v in (("val", "single"), ("sz", "4"), ("color", "DDE4EC")):
                bottom.set(qn(f"w:{k}"), v)
            borders.append(bottom)
            properties.append(borders)
            if r == 0:
                shade = OxmlElement("w:shd")
                for k, v in (("val", "clear"), ("color", "auto"), ("fill", SOFT)):
                    shade.set(qn(f"w:{k}"), v)
                properties.append(shade)
        t.rows[r]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    repeat = OxmlElement("w:tblHeader")
    t.rows[0]._tr.get_or_add_trPr().append(repeat)
    gap = d.add_paragraph()
    gap.paragraph_format.space_after = Pt(4)
    gap.runs or gap.add_run("").font.__setattr__("size", Pt(4))


def picture(d, path, alt, caption):
    p = d.add_paragraph()
    p.paragraph_format.keep_with_next = True
    p.paragraph_format.space_after = Pt(0)
    shape = p.add_run().add_picture(str(path), width=Cm(15))
    shape._inline.docPr.set("descr", alt)
    d.add_paragraph(caption, style="Caption")


def to_pdf(path):
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        log.warning("LibreOffice not found: %s was not converted to PDF", path.name)
        return
    subprocess.run(
        [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(path.parent), str(path)],
        check=True,
        capture_output=True,
        timeout=180,
    )


# ------------------------------------------------------------------ memo
def memo(f: Facts):
    g = f["global"]["200"]
    change = f["statistics"]["change_since_2011"]["all_matched_corridors"]
    bank, digital = f.paired("bank_minus_mto_at_200"), f.paired("digital_minus_not_digital_at_200")
    uk, de, ssa = f.market("United Kingdom"), f.market("Germany"), f.region("Sub-Saharan Africa")
    china, india, thailand = (f.corridor(f"Germany to {n}") for n in ("China", "India", "Thailand"))
    rwanda = f.corridor("United Kingdom to Rwanda")
    same = f["regression"]["same_service_trend"]["total"]["same_service_change"]
    d = document(
        "International transfer pricing: where to look first",
        "Management memo. Prices observed in the 2025 Q3 survey, not current market prices. The company and its decision are hypothetical; the price data is real.",
        "From: Munesh Kumar, Data Analyst     To: Commercial, Product and Finance leadership",
    )
    paragraph(
        d,
        f"**Recommendation.** Investigate Germany to China first. It stays in our top 20 under {100 * china['random_weight_top20_share']:.0f}% of random weightings, more than any other corridor, and even its three cheapest providers charged {china['best_three_cost_pct']:.1f}% over the last four surveys. Do not commit budget until demand, licences and payout costs are checked, because this data holds prices only.",
    )
    d.add_heading("What we found", 1)
    for text in (
        f"**Sending US$200 cost {g['average']:.2f}% on average in 2025 Q3, but half of services cost {g['median']:.2f}% or less.** A small number of very expensive services lift the average. One service in three costs 3% or less, the United Nations goal for the average.",
        f"**Fees have fallen; the exchange-rate margin has barely moved.** In corridors observed in both 2011 and 2025, cost fell {abs(change['change_pts']['total']):.1f} points, almost all of it fees. Even so, the same services followed since 2016 cut their prices by only {abs(same['estimate']):.1f} points. The rest of the fall in the average since then comes from which services were surveyed.",
        f"**The lowest-fee provider cost more overall in {f['fee_only']['200']['affected']} of {f['fee_only']['200']['markets']} corridors ({f['fee_only']['200']['pct_markets_fee_misleads']:.1f}%).** Each had at least four providers. The potential extra cost in the affected corridors averaged US${f['fee_only_when_misled']['extra_usd']:.2f} on US$200.",
        f"**Banks are expensive and digital transfers are cheap.** In the same corridor, banks cost {bank['mean_gap_pts']:.1f} points more than money transfer operators, and digital transfers cost {abs(digital['mean_gap_pts']):.1f} points less than others.",
        f"**We tested our ranking on the past, and a simpler one did better.** Each year from 2015 to 2024, {f.rule('Evidence-led'):.0f}% of the score's top 20 corridors were still open a year later, against {f.rule('Chance'):.0f}% by chance. Ranking on cost alone reached {f.rule('Cost alone'):.0f}%. So cost should do the screening, and the other factors only help to choose. Germany to China ranks {china['rank_on_cost_alone']}th of {f['opportunity']['eligible_corridors']} on cost alone.",
    ):
        paragraph(d, text, "List Bullet")
    d.add_heading("United Kingdom and Germany", 1)
    paragraph(
        d,
        f"Both are cheaper than other sending markets: {uk['average']:.1f}% from the UK and {de['average']:.1f}% from Germany, averaged over corridors, against {f.market('Other')['average']:.1f}% elsewhere. The make-up differs. UK quotes carry more exchange-rate margin ({uk['fx']:.1f}%) than fee ({uk['fee']:.1f}%). German quotes are mostly fee ({de['fee']:.1f}% against {de['fx']:.1f}%), partly because many euro transfers are paid out in euros.",
    )
    d.add_heading("Where to look, and why", 1)
    rows = []
    for c, action in (
        (china, "Investigate first: demand, costs, licensing in China"),
        (thailand, "Cheap options exist: research who can use them first"),
        (india, "Crowded and cheap at the best end: low priority for entry"),
        (rwanda, "Best UK candidate, but depends on the strategy chosen"),
    ):
        rows.append(
            [
                c["corridor_name"],
                f"{c['cost_level_pct']:.1f}%",
                f"{c['best_three_cost_pct']:.1f}%",
                f"US${2 * c['customer_gap_pts']:.2f}",
                action,
            ]
        )
    grid(
        d,
        ["Corridor", "Typical provider", "Three cheapest", "Gap on US$200", "What to do"],
        rows,
        [4.0, 2.3, 2.3, 2.2, 6.0],
    )
    paragraph(
        d,
        "Figures are averages of the last four surveys. Thailand to China and Thailand to Indonesia also score highly worldwide, with typical costs near 15% or more. They matter only if entering Thailand is an option. The gap is the typical provider less the average of the three cheapest. It is a potential saving, not a realised one.",
    )
    d.add_heading("What a price cut would have to achieve", 1)
    k = f["scenario"]
    paragraph(
        d,
        f"Our illustrative model cuts the price of a US$200 transfer from {k['current_price_pct']:.1f}% to {k['proposed_price_pct']:.1f}%. The customer's price falls by US${k['saving_per_transfer']:.2f}. With the assumed costs, a price {100 * abs(k['price_change']):.1f}% lower needs {100 * k['extra_volume_needed']:.0f}% more transfers to keep the same contribution. That is the hurdle, not a forecast: nothing in the data shows how customers would respond. The costs and volumes are assumptions, so use the Excel model with our own figures.",
    )
    d.add_heading("Limits that could change these conclusions", 1)
    for text in (
        "These are survey quotes. There is no information on volumes, customers, market share, cost or profit.",
        f"Some survey amounts have lost value since 2009. Sub-Saharan Africa's published {ssa['published_pct']:.1f}% falls to between 6.0% and 7.8% when only amounts really worth about US$200 are kept, depending on how strictly that is defined.",
        "The latest prices are from 2025 Q3. No later survey was found in December 2026.",
    ):
        paragraph(d, text, "List Bullet")
    d.add_heading("Next steps", 1)
    for text in (
        "Finance: replace the model's cost and volume assumptions with our own figures.",
        "Compliance: confirm what serving Germany to China requires, including payout partners.",
        "Product: collect current prices for Germany to China by hand, since the survey is more than a year old.",
        "Commercial: estimate yearly demand, and decide whether the aim is affordability, competition or growth. The UK shortlist depends on that choice.",
    ):
        paragraph(d, text, "List Number")
    path = REPORTS / "Executive_Memo.docx"
    d.save(path)
    to_pdf(path)


# ------------------------------------------------------------------ decision memo
def china_chart(f: Facts):
    """Twelve surveys of one corridor against the middle corridor: the evidence behind the recommendation."""
    rows = f["china_history"]
    fig, ax = axes(3.9, 2.95)
    ax.grid(axis="y", color="#E8EDF3")
    x = range(len(rows))
    for key, colour, label, style, shift in (
        ("typical", INK, "Typical provider", "-", 0),
        ("best_three", FEE, "Three cheapest", "-", 5),
        ("middle", GREY, "Middle corridor", (0, (4, 3)), -5),
    ):
        values = [r[key] for r in rows]
        ax.plot(x, values, color=f"#{colour}", linewidth=2, linestyle=style)
        ax.annotate(f"{label} {values[-1]:.1f}%", (len(rows) - 1, values[-1]), xytext=(6, shift), textcoords="offset points", va="center", color=f"#{colour}", fontsize=8.5, linespacing=1.05)  # fmt: skip
    ticks = [i for i, r in enumerate(rows) if r["period_label"].endswith(("Q1", "Q4"))][::2]
    ax.set_xticks(ticks, [rows[i]["period_label"] for i in ticks])
    ax.set_ylim(0, 10)
    ax.set_yticks([0, 5, 10], ["0%", "5%", "10%"])
    return save(fig, "germany_to_china")


def fill(cell, colour):
    shade = OxmlElement("w:shd")
    for k, v in (("val", "clear"), ("color", "auto"), ("fill", colour)):
        shade.set(qn(f"w:{k}"), v)
    cell._tc.get_or_add_tcPr().append(shade)


def margins(cell, top=80, bottom=80, left=160, right=160):
    """Cell padding in twentieths of a point."""
    box = OxmlElement("w:tcMar")
    for side, size in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        element = OxmlElement(f"w:{side}")
        element.set(qn("w:w"), str(size))
        element.set(qn("w:type"), "dxa")
        box.append(element)
    cell._tc.get_or_add_tcPr().append(box)


def put(cell, text, size=10.0, colour=TEXT, after=0.0, first=False, style=None):
    """Add a paragraph to a cell. **double asterisks** mark bold."""
    p = cell.paragraphs[0] if first else cell.add_paragraph()
    if style:
        p.style = style
    p.paragraph_format.space_before, p.paragraph_format.space_after = Pt(0), Pt(after)
    p.paragraph_format.line_spacing = 1.0
    for i, part in enumerate(minus(text).split("**")):
        run = p.add_run(part)
        run.bold, run.font.size, run.font.color.rgb = bool(i % 2) or None, Pt(size), RGBColor.from_string(colour)  # fmt: skip
    return p


def blocks(d, widths):
    """A one-row borderless table: the memo's way of placing things side by side."""
    t = d.add_table(rows=1, cols=len(widths))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    for cell, column, width in zip(t.rows[0].cells, t.columns, widths, strict=True):
        cell.width = column.width = Cm(width)
    return t.rows[0].cells


def delete(p):
    p._p.getparent().remove(p._p)


def gap(d, size):
    p = d.add_paragraph()
    p.paragraph_format.space_after = p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.line_spacing = Pt(size)


def decision(f: Facts):
    """One page: the recommendation, the decision asked for, the evidence, the risks and who does what."""
    china, k = f.corridor("Germany to China"), f["scenario"]
    years = 12
    d = document("Decision memo: investigate Germany to China", None, None)
    delete(d.paragraphs[0])
    section = d.sections[0]
    section.left_margin = section.right_margin = Cm(1.7)
    section.top_margin, section.bottom_margin, section.footer_distance = Cm(1.3), Cm(1.5), Cm(0.7)
    d.styles["List Bullet"].paragraph_format.left_indent = Cm(0.45)
    d.styles["List Bullet"].paragraph_format.first_line_indent = Cm(-0.45)
    wide = 17.6

    (top,) = blocks(d, [wide])
    fill(top, INK)
    margins(top, 170, 190, 260, 260)
    put(
        top,
        "EXECUTIVE DECISION MEMO  |  FOR THE COMMERCIAL COMMITTEE",
        8.5,
        "C9D4E3",
        3,
        first=True,
    )
    put(top, "**Investigate Germany to China as a lower-priced provider**", 17, "FFFFFF", 3)
    put(
        top,
        "This recommends an investigation only. Market entry remains unapproved.",
        10.5,
        "FFFFFF",
    )

    (ask,) = blocks(d, [wide])
    fill(ask, SOFT)
    margins(ask, 120, 130, 260, 260)
    put(ask, "**Decision requested:** approve a desk investigation and name an owner for each step below. The committee would decide on entry later, with the results.", 10.5, INK, first=True)  # fmt: skip
    gap(d, 8)

    cells = blocks(d, [wide / 4] * 4)
    for cell, (value, name, note) in zip(cells, (
        (f"{china['cost_level_pct']:.1f}%", "Typical provider", f"US${2 * china['cost_level_pct']:.2f} on US$200"),
        (f"{china['best_three_cost_pct']:.1f}%", "Three cheapest", f"US${2 * china['customer_gap_pts']:.2f} less for the customer"),
        (f"{china['rank_on_cost_alone']}th", "Rank on cost alone", f"Of {f['opportunity']['eligible_corridors']} scored corridors"),
        (f"{100 * china['random_weight_top20_share']:.0f}%", "Stays in the top 20", "Across 5,000 random weightings"),
    ), strict=True):  # fmt: skip
        margins(cell, 40, 40, 100, 60)
        put(cell, f"**{value}**", 22, FEE, 0, first=True)
        put(cell, f"**{name}**", 10, INK)
        put(cell, note, 9, MUTED)
    gap(d, 8)

    left, right = blocks(d, [8.3, 9.3])
    margins(left, 0, 0, 100, 200)
    margins(right, 0, 0, 60, 0)
    put(left, "**Commercial evidence**", 12, INK, 3, first=True)
    for text in (
        f"The price was above the middle corridor in **all of the last {years} surveys**.",
        f"Even the three cheapest providers are expensive here. In {sum(r['route'] != 'Room to undercut' for r in f['shortlist'])} of the 11 corridors on our shortlist, cheap options already exist.",
        f"About {china['provider_count']:.0f} providers were observed in each survey.",
    ):
        put(left, text, 10, TEXT, 3, style="List Bullet")
    put(left, "**Does this kind of signal last?**", 12, INK, 3).paragraph_format.space_before = Pt(
        5
    )
    put(left, f"Over ten past years, **{f.rule('Cost alone')}%** of the corridors picked on cost alone were still open a year later. Our weighted score reached {f.rule('Evidence-led')}%, and chance {f.rule('Chance')}%. Open means still expensive, with a wide gap to the cheapest providers.", 10)  # fmt: skip
    put(right, "**Germany to China has stayed expensive**", 12, INK, 0, first=True)
    put(right, f"Cost of sending US$200, {f['china_history'][0]['period_label']} to {f['china_history'][-1]['period_label']}", 9, MUTED, 2)  # fmt: skip
    shape = right.add_paragraph().add_run().add_picture(str(china_chart(f)), width=Cm(8.8))
    shape._inline.docPr.set("descr", "Line chart. The typical provider from Germany to China charged 7.7% to 9.1%, its three cheapest less, and the middle corridor about 4%.")  # fmt: skip
    gap(d, 8)

    left, right = blocks(d, [8.8, 8.8])
    for cell in (left, right):
        margins(cell, 120, 120, 200, 200)
    fill(left, design.PAGE.lstrip("#"))
    fill(right, AMBER_SOFT)
    put(left, "**How strong is the evidence?**", 12, INK, 3, first=True)
    put(left, "**Strong:** prices were high in the surveys.", 10, TEXT, 2)
    put(left, "**Moderate:** they will stay high. Most similar corridors did, but about one in five did not.", 10, TEXT, 2)  # fmt: skip
    put(left, "**None:** customers would switch, or serving them would be profitable. Prices cannot show this.", 10)  # fmt: skip
    put(right, "**Business risks**", 12, AMBER_TEXT, 3, first=True)
    for text in (
        "Demand may be too small, or licence limits in China too tight.",
        "Payout, fraud and compliance costs may use up the price gap.",
        f"In an illustrative model, cutting the price from {k['current_price_pct']:.1f}% to {k['proposed_price_pct']:.1f}% needs {100 * k['extra_volume_needed']:.0f}% more transfers to earn the same.",  # fmt: skip
    ):
        put(right, text, 10, TEXT, 2, style="List Bullet")
    gap(d, 8)

    title = d.add_paragraph()
    title.paragraph_format.space_after = Pt(3)
    title.paragraph_format.left_indent = Cm(0.18)
    run = title.add_run("Evidence still required, and who should provide it")
    run.bold, run.font.size, run.font.color.rgb = True, Pt(12), RGBColor.from_string(INK)
    grid(
        d,
        ["Next step", "Question it answers", "Responsible"],
        [
            ["1. Collect prices by hand on one day", "Is it still expensive? The last survey is from 2025 Q3", "Product"],
            ["2. Estimate yearly transfers and customers", "Is there enough demand?", "Commercial"],
            ["3. Confirm licence and payout partner needs", "Are we allowed to serve it, and through whom?", "Compliance and legal"],
            ["4. Replace the model's assumed costs", "Would a lower price cover its costs?", "Finance"],
            ["5. Return to the committee with the answers", "Should we consider entry, or stop?", "Investigation owner"],
        ],
        [7.0, 6.9, 3.7],
        9.5,
    )  # fmt: skip
    delete(d.paragraphs[-1])
    footer = section.footer.paragraphs[0]
    for run in footer.runs[1:]:
        run._r.getparent().remove(run._r)
    footer.runs[0].text = f"{SOURCE}. Prices are averages of the last four surveys to 2025 Q3 unless stated, not current market prices. Hypothetical company. Not endorsed by the World Bank. By Munesh Kumar."  # fmt: skip
    path = REPORTS / "Decision_Summary.docx"
    d.save(path)
    to_pdf(path)


# ------------------------------------------------------------------ findings report
def findings(f: Facts, images):
    g, s, cov = f["global"]["200"], f["statistics"], f["coverage"]
    matched, comparable = (
        s["change_since_2011"]["all_matched_corridors"],
        s["change_since_2011"]["matched_and_amount_still_comparable"],
    )
    model = f["regression"]["service_models"]["models"]["total"]
    model_fx = f["regression"]["service_models"]["models"]["fx"]["coefficients"]
    reg, entry = model["coefficients"], f["regression"]["provider_availability"]
    between, over_time = entry["typical"]["between_corridors"], entry["typical"]["within_corridor"]
    ssa = f.region("Sub-Saharan Africa")
    d = document(
        "What international transfers cost, and where prices leave room",
        "Analytical findings report. Survey prices from 2011 Q1 to 2025 Q3, not current market prices.",
        "Munesh Kumar, December 2026. The business scenario is hypothetical; the source data is real.",
    )
    d.add_heading("Summary", 1)
    for text in (
        f"Sending US$200 cost {g['average']:.2f}% on average in 2025 Q3 and {g['median']:.2f}% at the median, across {cov['services']:,} services in {cov['corridors']} corridors.",
        f"Cost in matched corridors has fallen {abs(matched['change_pts']['total']):.1f} points since 2011. Fees account for {abs(matched['change_pts']['fee']):.1f} of those points.",
        f"Within the same corridor, banks cost {f.paired('bank_minus_mto_at_200')['mean_gap_pts']:.1f} points more than money transfer operators and digital transfers {abs(f.paired('digital_minus_not_digital_at_200')['mean_gap_pts']):.1f} points less than others.",
        f"Eleven corridors stay in the top 20 under at least three of our four strategies and a majority of 5,000 random weightings (51% to 94%). Germany to China is the most stable. In five of the eleven even the cheapest three providers charge more than {f['opportunity']['undercut_threshold_pct']:.1f}%, so a lower price could undercut even them. Whether costs allow one is not known.",
        f"Tested on ten past years, the opportunity score found corridors that stayed open {f.rule('Evidence-led'):.0f}% of the time, against {f.rule('Chance'):.0f}% by chance. Ranking on cost alone did better, at {f.rule('Cost alone'):.0f}%.",
        "Corridors with more providers are cheaper. Whether adding a provider makes a corridor cheaper is not settled by this data.",
    ):
        paragraph(d, text, "List Bullet")

    d.add_heading("Data", 1)
    paragraph(
        d,
        f"The source is the World Bank's Remittance Prices Worldwide workbook, which records what researchers were quoted for sending about US$200 and US$500. It holds {cov['source_rows']:,} surveyed services over {cov['quarters']} quarters, {cov['corridors_ever']} corridors and, after matching spellings, {cov['providers_ever']} providers. Each service is priced at two amounts, which gives {cov['price_rows']:,} prices.",
    )
    paragraph(
        d,
        "Two supporting World Bank series are used: official exchange rates, to find what each survey amount is really worth today, and remittances received by country, as a rough guide to market size. The second is a country total, never a corridor volume.",
    )
    d.add_heading("What was left out of the headline figures", 2)
    reasons = {
        "Exchange rate not disclosed": "A 0% margin here means unknown, not free",
        "Sent from Russia": "The World Bank excludes these from its averages",
        "Total cost missing": "No published total to use",
    }
    grid(
        d,
        ["Reason", "Prices", "Why"],
        [
            [
                e["headline_status"],
                f"{e['price_rows']:,}",
                reasons.get(e["headline_status"], "Used in headline figures"),
            ]
            for e in f["exclusions"]
        ],
        [5.2, 2.6, 8.6],
    )
    paragraph(
        d,
        "Nothing was deleted. Excluded rows stay in the warehouse with their reason, so every count ties back to the source.",
    )
    d.add_heading("Data problems found", 2)
    for text in (
        "**Shrunken amounts.** The survey fixed each country's local amount in 2009. Türkiye's \"US$200\" is now worth about US$14, so a fixed bank fee appears as a cost above 100%. Amounts more than 30% away from their nominal value are kept out of comparisons between corridors.",
        '**A 0% margin that is not a good rate.** Many transfers are paid out in the sending currency, such as euros from Germany to Kosovo. No currency is converted, so there is no margin to measure. These are labelled "No conversion".',
        "**Official rates that are not market rates.** In Malawi, Nigeria and Myanmar at times, providers appear to lose money on every transfer because the official rate differs from the one people use. These prices are flagged and kept out of rankings.",
        "**Names.** Spellings of the same provider were merged automatically. Rebrands, such as TransferWise to Wise, were merged through a reviewed list.",
    ):
        paragraph(d, text, "List Bullet")

    d.add_heading("How cost is calculated", 1)
    paragraph(
        d,
        "Total cost % = fee % + FX margin %. Fee % is the fee divided by the amount sent. FX margin % = (interbank rate - customer's rate) / interbank rate. Both rates are quoted as receiving currency per unit of sending currency, so a positive margin costs the customer.",
    )
    identity = next(q for q in f["quality"] if q["check_name"].startswith("Fee + FX"))
    margin = next(q for q in f["quality"] if q["check_name"].startswith("FX margin differs"))
    paragraph(
        d,
        f"Recalculating each total from its parts matches the published total within 0.05 points for all but {identity['flagged']:,.0f} of {identity['tested']:,.0f} prices. Recalculating the margin from the two rates agrees within 0.5 points for {100 * (1 - margin['flagged'] / margin['tested']):.1f}%.",
    )
    matches = next(p["n"] for p in f["published"] if p["status"] == "Matches")
    paragraph(
        d,
        f"As an outside check, {matches} of 52 figures printed in World Bank reports were reproduced exactly from the rows. Two were not: the average for sending to Indonesia in 2025 Q1 (5.57% published, 5.76% here) and the Western Union and MoneyGram index (5.91% published, 5.84% here). The same report prints 32 figures for Indonesia, and the other 31 match. Leaving out the 25 services sent from the United States gives exactly 5.57%, so the report may have missed them. That is a hypothesis, not a finding. The index is unexplained: its published definition does not reproduce most quarters, and adding services sold through partners makes the fit worse. No recommendation uses either figure.",
    )

    d.add_heading("Fees fell, the exchange-rate margin barely moved", 1)
    picture(
        d,
        images["trend"],
        "Line chart of total cost, fee and FX margin from 2011 to 2025",
        "Average cost of sending US$200, all surveyed services.",
    )
    paragraph(
        d,
        f"The survey added corridors over time, so the fair test is the {matched['corridors']} corridors observed at both ends. There, cost fell from {matched['average_2011q1']:.1f}% to {matched['average_2025q3']:.1f}%, a change of {matched['change_pts']['total']:.1f} points (95% interval {ci(matched['change_ci95']['total'])}). The change in the margin was {matched['change_pts']['fx']:.2f} points ({ci(matched['change_ci95']['fx'])}), which is no clear change.",
    )
    paragraph(
        d,
        f"Keeping only corridors whose survey amount is still comparable gives a slightly different reading: the margin fell by {abs(comparable['change_pts']['fx']):.1f} points ({ci(comparable['change_ci95']['fx'])}), still far less than the {abs(comparable['change_pts']['fee']):.1f}-point fall in fees.",
    )
    d.add_heading("Most of the recent fall comes from which services are surveyed", 2)
    picture(d, images["same_service"], "Change in average cost for all services and for the same services", "Change in the cost of sending US$200 since 2016 Q2, in percentage points.")  # fmt: skip
    trend = f["regression"]["same_service_trend"]
    paragraph(
        d,
        f"An average falls when prices fall, and also when cheaper services join the survey. Comparing each of {trend['services']:,} services only with itself separates the two. Since 2016 Q2 the plain average fell {abs(trend['total']['plain_change']):.1f} points. The same services fell {abs(trend['total']['same_service_change']['estimate']):.1f} ({ci([abs(v) for v in reversed(trend['total']['same_service_change']['ci95'])])}). Their fees fell {abs(trend['fee']['same_service_change']['estimate']):.1f} points and their margins did not fall. So most of the fall reflects which services are surveyed, such as cheaper new ones, and not price cuts by existing ones.",
    )

    d.add_heading("Part of Africa's high cost is a measurement effect", 1)
    picture(
        d,
        images["regions"],
        "Published and like-for-like average cost by receiving region",
        "Published average against services whose amount is really worth US$140 to US$260 today, 2025 Q3.",
    )
    bands = s["amount_band_sensitivity"]
    paragraph(
        d,
        f'Sub-Saharan Africa\'s published average is {ssa["published_pct"]:.1f}%. Transfers from South Africa alone add {ssa["published_pct"] - f["africa_without_south_africa_pct"]:.1f} points to it, because their "US$200" amount is now worth about US$77 and fixed fees weigh more on a smaller sum. Using services whose amount is really near US$200 gives {ssa["like_for_like_pct"]:.1f}%. That figure depends on the definition: it ranges from {min(b["sub_saharan_africa_pct"] for b in bands):.1f}% to {max(b["sub_saharan_africa_pct"] for b in bands):.1f}% as the allowed band moves from 15% to 35%. The region is still among the more expensive ones, but by less than the headline suggests.',
    )
    paragraph(
        d,
        "Once amounts are comparable, South Asia is the only receiving region whose corridor costs differ clearly from the rest. It is cheaper.",
    )

    d.add_heading("What goes with a higher price", 1)
    picture(
        d,
        images["regression"],
        "Estimated cost differences by service feature",
        f"Differences between services in the same corridor and quarter, US$200, last four surveys. {model['observations']:,} prices in {model['clusters']} corridors. Intervals allow prices to move together by corridor and by provider.",
    )
    paragraph(
        d,
        f"Banks cost {reg['bank']['estimate']:.1f} points more than money transfer operators with the other features held equal. Services started online cost {abs(reg['started_online']['estimate']):.1f} points less. Slow transfers cost more, not less. Paying by card or cash makes no clear difference once these are accounted for. The bank gap is in the fee: banks' exchange-rate margins are not clearly different from operators'. Cash pickup is the opposite case, with a margin {model_fx['received_in_cash']['estimate']:.1f} points wider.",
    )
    paragraph(
        d,
        "These are associations. A bank may serve different customers or include other services, so the gap does not show what would happen if a bank changed its model.",
    )
    size = f.paired("cost_at_500_minus_200")
    paragraph(
        d,
        f"Sending US$500 through the same service costs {abs(size['mean_gap_pts']):.1f} points less than US$200. The whole gain comes from spreading the fee; the margin takes the same share of any amount.",
    )

    d.add_heading("Providers on the same routes", 1)
    paragraph(
        d,
        "Averages flatter providers that serve cheap corridors. The fair comparison is with the median provider in each corridor. The table shows each provider's middle corridor, so one extreme price cannot decide it. It covers providers seen in at least 20 corridors in 2025 Q3. Corridors surveyed are not market share. WorldRemit, Paysend and Wise are too close to rank: their 95% ranges overlap.",
    )
    grid(
        d,
        [
            "Provider",
            "Corridors",
            "Against median (pts)",
            "Rank on fee",
            "Rank on total",
            "Volatility (pts)",
        ],
        [
            [
                p["provider_name"],
                p["corridors"],
                f"{p['premium']:+.2f}",
                f"{p['rank_on_fee']:.1f}",
                f"{p['rank_on_total']:.1f}",
                f"{p['volatility']:.2f}",
            ]
            for p in f["providers"]
        ],
        [4.4, 2.2, 3.2, 2.2, 2.4, 2.6],
    )
    wise, xoom = (
        next(p for p in f["providers"] if p["provider_name"] == n) for n in ("Wise", "Xoom")
    )
    paragraph(
        d,
        f"Wise shows the pattern most clearly: its average rank improves from {wise['rank_on_fee']:.1f} on fees to {wise['rank_on_total']:.1f} on total cost, because its margin is close to zero. Xoom moves the other way, from {xoom['rank_on_fee']:.1f} to {xoom['rank_on_total']:.1f}.",
    )

    d.add_heading("Competition", 1)
    paragraph(
        d,
        f"Corridors with twice as many providers cost about {abs(0.693 * between['estimate']):.1f} points less. Inside one corridor over time the link is weaker, {0.693 * over_time['estimate']:.1f} points per doubling ({ci([0.693 * v for v in over_time['ci95']])}), and whether it is clear of zero depends on the model. The survey also changes which providers it covers. So the question of whether entry lowers prices stays open.",
    )

    d.add_heading("How provider positions changed", 1)
    history = f["provider_history"]
    moved = [r for r in history["matched_change"] if "gap_now" in r]
    grid(
        d,
        ["Provider", "Same corridors", "Gap 2017", "Gap now", "Own price", "Market price"],
        [[r["provider"], r["matched"], f"{r['gap_before']:+.1f}", f"{r['gap_now']:+.1f}", f"{r['price_change']:+.1f}", f"{r['market_change']:+.1f}"] for r in moved],
        [4.4, 2.6, 2.2, 2.2, 2.4, 2.6],
    )  # fmt: skip
    lead = next(r for r in moved if r["provider"] == "Wise")
    stay, cuts = history["staying_cheap"], history["fee_cuts"]
    paragraph(
        d,
        f"Points against the median provider, and change in price, in corridors where the provider was surveyed in both periods. Wise's lead shrank from {abs(lead['gap_before']):.1f} to {abs(lead['gap_now']):.1f} points. Its own price hardly moved: the market became cheaper. Each column is the middle corridor, so columns do not add up exactly. MoneyGram and Western Union moved from above the median to just below it.",
    )
    paragraph(
        d,
        f"Cheap positions last, up to a point. {stay['top_three_kept']:.0f}% of top-three places were still held a year later, and {stay['reached_from_outside']:.0f}% of other providers had reached the top three. There is no sign that providers pay for fee cuts with wider margins: the margin rose after {cuts['margin_up_after_cut']['share']:.0f}% of {cuts['fee_cuts']:,} fee cuts, and in {cuts['margin_up_when_fee_same']['share']:.0f}% of cases where the fee did not change.",
    )

    d.add_heading("Corridors to investigate", 1)
    picture(
        d,
        images["shortlist"],
        "Robustness of the eleven consistently high corridors",
        "Corridors ranked in the top 20 under at least three of four strategies and at least half of random weightings.",
    )
    grid(
        d,
        ["Corridor", "Typical", "Three cheapest", "Providers", "Route", "Compliance"],
        [
            [
                r["corridor_name"],
                f"{r['cost_level_pct']:.1f}%",
                f"{r['best_three_cost_pct']:.1f}%",
                f"{r['provider_count']:.1f}",
                r["route"],
                "Review first" if r["needs_compliance_review"] else "Standard",
            ]
            for r in f["shortlist"]
        ],
        [4.3, 1.5, 1.8, 1.8, 4.9, 2.3],
        9,
    )
    paragraph(
        d,
        "**Room to undercut** means even the three cheapest providers are expensive, so a lower price would undercut them. **Cheap options already exist** means lower-priced alternatives are already in the survey. Further research is needed to establish their accessibility, customer adoption and competitive appeal. Italy to Serbia is the clearest case: money transfer operators were quoted at about 3% and the banks between 18% and 36%.",
    )
    paragraph(
        d,
        "The score uses five factors: typical cost, how long the corridor has been expensive, the gap to the three cheapest, how few providers there are, and remittances received by the country. Cost and persistence are correlated (0.7), so dropping either one was tested: 17 of the top 20 stay. Dropping the customer gap changes the list most, leaving 10 of 20. Four strategies use different hypothetical weights.",
    )
    d.add_heading("Would the score have worked in the past?", 2)
    picture(d, images["backtest"], "Share of picked corridors still open a year later, by ranking rule", "Top 20 corridors at ten yearly starting points. Open: four surveys later, still in the most expensive quarter of corridors, with a gap to the three cheapest providers at or above the middle corridor's.")  # fmt: skip
    test = f["backtest"]["headline_minus_others"]["Cost alone"]
    paragraph(
        d,
        f"Each ranking was rebuilt with only surveys dated up to its starting point, as they stand in today's file. Test rules were written down before any result was seen. The score beat chance easily, but ranking on cost alone beat the score by {abs(100 * test['difference']):.0f} points ({ci([abs(100 * v) for v in reversed(test['ci95'])], 0)}), and also led in the last three years, which were held back. Few providers and a large receiving market did not help to predict lasting price gaps. They remain in the score as business preferences, and the weights were not changed to fit the past. Nothing here tests demand, entry or profit.",
    )
    rates = {r["rule"]: r for r in f["backtest"]["results"]["all"]}
    counts = lambda name: f"{rates[name]['picks_open']} of {rates[name]['picks_measured']} ({100 * rates[name]['hit_rate']:.1f}%)"  # fmt: skip # noqa: E731
    close = next(
        r for r in f["backtest"]["against_cost_alone"] if r["rule"] == "Customer affordability"
    )
    paragraph(
        d,
        f"Customer affordability weights scored {counts('Customer affordability')} and cost alone {counts('Cost alone')}. Before rounding, the gap is {100 * close['difference']:.1f} points, with an interval from {ci([100 * v for v in close['ci95']])}. It is not statistically clear, and the two lists share {close['picks_in_common']} of 200 picks. We recommend cost alone because it was the benchmark set before the test, ranks on one observed price and needs no weights. Picks that could not be measured a year later are left out. Counting them all as closed or all as open changes the gap to {100 * close['if_missing_failed']['difference']:.1f} or {100 * close['if_missing_succeeded']['difference']:.1f} points, still with intervals that include zero.",
    )
    out = f["opportunity"]["screened_out"]
    paragraph(
        d,
        f"{sum(out.values())} of 348 corridors were screened out before scoring, mostly because the survey amount has shrunk or fewer than four providers were seen. Countries under an FATF call for action are excluded. Those under increased monitoring or with a UK sanctions regime are kept but marked **Review first**. **Standard** means only that the receiving country was on neither list on the date checked. This is a screen, not a legal opinion.",
    )

    d.add_heading("Receiving countries by income", 1)
    income = f["affordability"]
    poor = income["same_sender_against_lower_middle"]["coefficients"]["Low income"]
    paragraph(
        d,
        f"{100 * income['corridors_above_5pct'] / income['corridors']:.0f}% of corridors average above 5%, the level the United Nations target says no corridor should exceed. Corridors to low-income countries look the most expensive. From the same sending country they cost {poor['estimate']:.1f} points more than those to lower-middle-income countries, but the interval runs from {ci(poor['ci95'])}, so the difference is not established. National income per person was not used to judge affordability: it describes no actual family.",
    )

    d.add_heading("Pricing scenario", 1)
    k = f["scenario"]
    paragraph(
        d,
        f"The Excel model compares a current and a proposed price. In the base case the price of a US$200 transfer falls from {k['current_price_pct']:.1f}% to {k['proposed_price_pct']:.1f}%. Contribution per transfer falls from US${k['current_contribution']:.2f} to US${k['proposed_contribution']:.2f}, so volume would need to rise {100 * k['extra_volume_needed']:.0f}% to make up for it. All costs and volumes are illustrative.",
    )
    paragraph(
        d,
        f"The hurdle can be stated in three ways, and they are not the same number. Over the whole cut, the price falls {100 * abs(k['price_change']):.1f}% and transfers must rise {100 * k['extra_volume_needed']:.0f}%. The first 1% off today's price alone needs {100 * k['first_percent_needs']:.1f}% more transfers, and later cuts need more. As a constant elasticity, the whole cut needs {k['elasticity_needed']:.2f}, which is ln({1 + k['extra_volume_needed']:.2f}) divided by ln({1 + k['price_change']:.3f}). All three are requirements under assumed costs. No demand response is estimated here, because a price survey holds no volumes.",
    )

    d.add_heading("Limits", 1)
    for text in (
        "The survey chooses corridors and providers; it is not a random sample of transfers. Intervals show how far results depend on which corridors were surveyed, not what customers on average paid.",
        "Averages count every surveyed service once. Volumes are not available, so no figure here is weighted by how much money moves.",
        "Prices are from 2025 Q3, more than a year before this report.",
        "The 30% band for a comparable amount is a judgement. The eleven consistent corridors are the same at 25%.",
        "At today's rates the UK amount of GBP 120 and the euro amount of EUR 140 are worth about US$158, so UK and German fee percentages are slightly high for a true US$200.",
    ):
        paragraph(d, text, "List Bullet")
    d.add_heading("What is needed before investing", 1)
    paragraph(
        d,
        "Transaction demand by corridor, customer acquisition cost, licensing and partner terms, the cost of liquidity, fraud and compliance, and current prices collected by hand. None of these is in the data.",
    )
    d.add_heading("How to check this work", 1)
    paragraph(
        d,
        "The repository rebuilds every figure from the source file. The warehouse has 237 automated checks, and a separate Python calculation that does not use the warehouse reproduces the main results. The backtest, regressions and provider history were each calculated a second way. See docs/reconciliation.md.",
    )
    path = REPORTS / "Findings_Report.docx"
    d.save(path)
    to_pdf(path)


# ------------------------------------------------------------------ slides
def colour(value):
    return SlideColour.from_string(value)


class Deck:
    def __init__(self):
        self.p = Presentation()
        self.p.slide_width, self.p.slide_height = Inches(13.333), Inches(7.5)
        self.p.core_properties.author, self.p.core_properties.title = (
            "Munesh Kumar",
            "International transfer pricing: where to look first",
        )
        self.p.core_properties.comments = ""
        self.p.core_properties.created = self.p.core_properties.modified = dt.datetime.now(dt.UTC)
        self.p.core_properties.last_modified_by = "Munesh Kumar"
        theme = next(
            r.target_part
            for r in self.p.slide_master.part.rels.values()
            if r.reltype.endswith("/theme")
        )
        theme._blob = re.sub(
            rb'(<a:(?:major|minor)Font>\s*<a:latin typeface=")[^"]*',
            rb"\g<1>" + FONT.encode(),
            theme.blob,
        )
        self.layout = self.p.slide_layouts[5]  # title only
        for shape in list(self.layout.placeholders):
            if shape.placeholder_format.type != 1 and shape.placeholder_format.idx != 0:
                shape._element.getparent().remove(shape._element)
        title = self.layout.placeholders[0]
        title.left, title.top, title.width, title.height = (
            Inches(0.6),
            Inches(0.42),
            Inches(12.1),
            Inches(1.0),
        )
        self.n = 0

    def slide(self, title, notes, dark=False):
        s = self.p.slides.add_slide(self.layout)
        self.n += 1
        if dark:
            s.background.fill.solid()
            s.background.fill.fore_color.rgb = colour(INK)
        frame = s.shapes.title.text_frame
        frame.text, frame.word_wrap = title, True
        frame.vertical_anchor = MSO_ANCHOR.TOP
        frame.margin_left = 0
        p = frame.paragraphs[0]
        p.alignment = 1
        p.font.size, p.font.bold, p.font.name = SlidePt(28), True, FONT
        p.font.color.rgb = colour("FFFFFF" if dark else INK)
        s.notes_slide.notes_text_frame.text = notes
        if not dark:
            self.text(
                s,
                (0.6, 7.0, 11.4, 0.3),
                [
                    (
                        SOURCE + ". 2025 Q3 survey unless stated, not current market prices.",
                        10,
                        False,
                        MUTED,
                    )
                ],
            )
            self.text(s, (12.2, 7.0, 0.55, 0.3), [(str(self.n), 10, False, MUTED)], align=3)
        return s

    def text(self, s, box, lines, align=1, gap=6, anchor=MSO_ANCHOR.TOP):
        """lines: (text, size, bold, colour). **x** inside text is bold."""
        shape = s.shapes.add_textbox(*(Inches(v) for v in box))
        frame = shape.text_frame
        frame.word_wrap, frame.vertical_anchor = True, anchor
        frame.margin_left = frame.margin_right = frame.margin_top = frame.margin_bottom = 0
        for i, (text, size, bold, ink) in enumerate(lines):
            p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
            p.alignment, p.space_after = align, SlidePt(gap)
            for j, part in enumerate(text.split("**")):
                run = p.add_run()
                run.text = part
                run.font.size, run.font.bold, run.font.name, run.font.color.rgb = (
                    SlidePt(size),
                    bold or bool(j % 2),
                    FONT,
                    colour(ink),
                )
        return shape

    def panel(self, s, box, fill=SOFT):
        shape = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, *(Inches(v) for v in box))
        shape.fill.solid()
        shape.fill.fore_color.rgb = colour(fill)
        shape.line.fill.background()
        style = shape._element.find(qn_slide("p:style"))
        if style is not None:
            shape._element.remove(style)
        return shape

    def chart(
        self,
        s,
        box,
        kind,
        categories,
        series,
        alt,
        number='0.0"%"',
        labels=True,
        legend=True,
        maximum=None,
        minimum=None,
        overlap=100,
        gap=55,
        points=None,
    ):
        data = CategoryChartData(number_format=number)
        data.categories = categories
        for name, values, _ in series:
            data.add_series(name, values)
        frame = s.shapes.add_chart(kind, *(Inches(v) for v in box), data)
        frame._element.nvGraphicFramePr.cNvPr.set("descr", alt)
        chart = frame.chart
        chart.has_title = False
        chart.font.size, chart.font.name, chart.font.color.rgb = (
            SlidePt(12),
            FONT,
            colour(TEXT),
        )
        chart.has_legend = legend and len(series) > 1
        if chart.has_legend:
            chart.legend.position, chart.legend.include_in_layout = XL_LEGEND_POSITION.TOP, False
        line = kind in (XL_CHART_TYPE.LINE,)
        chart.value_axis.has_major_gridlines = line
        if line:
            chart.value_axis.major_gridlines.format.line.color.rgb = colour("E1E7EE")
        chart.value_axis.visible = line
        chart.value_axis.format.line.fill.background()
        (
            chart.value_axis.tick_labels.number_format,
            chart.value_axis.tick_labels.number_format_is_linked,
        ) = '0"%"', False
        chart.category_axis.format.line.color.rgb = colour("B9C5D3")
        chart.category_axis.has_major_gridlines = False
        chart.category_axis.tick_label_position = XL_TICK_LABEL_POSITION.LOW
        if maximum is not None:
            chart.value_axis.maximum_scale = maximum
        if minimum is not None:
            chart.value_axis.minimum_scale = minimum
        if kind in (XL_CHART_TYPE.BAR_CLUSTERED, XL_CHART_TYPE.BAR_STACKED):
            chart.category_axis.reverse_order = True
        plot = chart.plots[0]
        if not line:
            plot.gap_width = gap
            if len(series) > 1 or "STACKED" in str(kind):
                plot.overlap = overlap
        for item, (_, _, ink) in zip(plot.series, series, strict=True):
            if line:
                item.format.line.color.rgb, item.format.line.width, item.smooth = (
                    colour(ink),
                    SlidePt(2.25),
                    False,
                )
                item.marker.style = XL_MARKER_STYLE.NONE
            else:
                item.format.fill.solid()
                item.format.fill.fore_color.rgb = colour(ink)
                item.invert_if_negative = False
                for i, shade in (points or {}).items():
                    item.points[i].format.fill.solid()
                    item.points[i].format.fill.fore_color.rgb = colour(shade)
        if labels and not line:
            plot.has_data_labels = True
            tags = plot.data_labels
            tags.number_format, tags.number_format_is_linked, tags.show_value = number, False, True
            tags.font.size, tags.font.name = SlidePt(12), FONT
            stacked = "STACKED" in str(kind)
            tags.font.color.rgb = colour("FFFFFF" if stacked else INK)
            tags.position = XL_LABEL_POSITION.CENTER if stacked else XL_LABEL_POSITION.OUTSIDE_END
        return chart

    def table(self, s, box, header, rows, widths, size=13, row_height=0.4):
        x, y, w, _ = box
        shape = s.shapes.add_table(
            len(rows) + 1,
            len(header),
            Inches(x),
            Inches(y),
            Inches(w),
            Inches(row_height * (len(rows) + 1)),
        )
        t = shape.table
        properties = shape._element.graphic.graphicData.tbl.tblPr
        properties.set("bandRow", "0")
        for c, width in enumerate(widths):
            t.columns[c].width = Inches(width)
        for r, values in enumerate([header, *rows]):
            t.rows[r].height = Inches(row_height)
            for c, value in enumerate(values):
                item = t.cell(r, c)
                item.fill.solid()
                item.fill.fore_color.rgb = colour(
                    INK if r == 0 else "FFFFFF" if r % 2 else "F4F6F9"
                )
                item.margin_top = item.margin_bottom = Inches(0.04)
                item.vertical_anchor = MSO_ANCHOR.MIDDLE
                p = item.text_frame.paragraphs[0]
                p.text = str(value)
                number = all(str(row[c])[:1] in "-+−0123456789U" for row in rows)
                p.alignment = 3 if number else 1
                p.font.size, p.font.name, p.font.bold = SlidePt(size), FONT, r == 0
                p.font.color.rgb = colour("FFFFFF" if r == 0 else TEXT)


def slides(f: Facts):
    g, s, cov = f["global"]["200"], f["statistics"], f["coverage"]
    change, uk, de = (
        s["change_since_2011"]["all_matched_corridors"],
        f.market("United Kingdom"),
        f.market("Germany"),
    )
    bank, digital, k = (
        f.paired("bank_minus_mto_at_200"),
        f.paired("digital_minus_not_digital_at_200"),
        f["scenario"],
    )
    china = f.corridor("Germany to China")
    d = Deck()
    b = lambda t, size=17: (t, size, False, TEXT)  # noqa: E731
    h = lambda t, size=17: (t, size, True, INK)  # noqa: E731

    x = d.slide(
        "International transfer pricing: where to look first",
        "Opening. Make clear that the company is hypothetical and the prices are real survey data. The question is which corridors deserve a proper commercial look, not where to launch.",
        dark=True,
    )
    t = x.shapes.title
    t.left, t.top, t.width, t.height = Inches(0.6), Inches(2.3), Inches(12.1), Inches(1.1)
    x.shapes.title.text_frame.paragraphs[0].font.size = SlidePt(36)
    d.text(
        x,
        (0.6, 3.6, 10.5, 2.2),
        [
            (
                "A money transfer company is reviewing its prices and its next markets. Which corridors should it investigate, and what would it have to believe?",
                20,
                False,
                "D5DEE9",
            ),
            (
                "Munesh Kumar, December 2026. Hypothetical scenario, real World Bank price data.",
                14,
                False,
                "A9B8CA",
            ),
        ],
        gap=14,
    )

    x = d.slide(
        f"{cov['services']:,} prices in {cov['corridors']} corridors, checked against the World Bank",
        "Explain the basis quickly: survey quotes, no volumes. The 50 of 52 check is why the numbers can be trusted. The two misses are the Indonesia average and the international operator index.",
    )
    for i, (value, label) in enumerate(
        (
            (f"{cov['source_rows']:,}", "services surveyed since 2011"),
            (f"{cov['quarters']}", "quarters, 2011 Q1 to 2025 Q3"),
            (f"{cov['senders']} to {cov['receivers']}", "sending to receiving countries"),
            ("50 of 52", "published World Bank figures reproduced exactly"),
        )
    ):
        d.panel(x, (0.6 + i * 3.07, 1.75, 2.87, 1.75))
        d.text(
            x,
            (0.8 + i * 3.07, 1.95, 2.5, 1.4),
            [(value, 30, True, INK), (label, 14, False, MUTED)],
            gap=2,
        )
    d.text(
        x,
        (0.6, 3.95, 5.8, 2.8),
        [
            h("What is measured"),
            b("Total cost = fee + exchange-rate margin, as a share of the amount sent.", 16),
            b(
                "The margin is the gap between the interbank rate and the rate the customer gets.",
                16,
            ),
        ],
    )
    d.text(
        x,
        (6.9, 3.95, 5.8, 2.8),
        [
            h("What is not in the data"),
            b("Transaction volumes, customers, market shares, costs or profit.", 16),
            b("Anything after 2025 Q3. No later survey was found in December 2026.", 16),
        ],
    )

    x = d.slide(
        "Fees fell after 2011. The exchange-rate margin barely moved",
        "In corridors observed at both ends, cost fell 2.1 points and fees explain nearly all of it. The margin is now 30% of cost, up from 22%.",
    )
    yearly = [t for t in f["trend"] if t["period_label"].endswith("Q1")] + [f["trend"][-1]]
    d.chart(
        x,
        (0.5, 1.5, 8.0, 5.3),
        XL_CHART_TYPE.LINE,
        [t["period_label"].replace(" Q1", "") for t in yearly],
        [
            ("Total", [t["average"] for t in yearly], INK),
            ("Fee", [t["fee"] for t in yearly], FEE),
            ("FX margin", [t["fx"] for t in yearly], FX),
        ],
        "Total cost, fee and FX margin by year",
        minimum=0,
        maximum=10,
    )
    d.text(
        x,
        (8.9, 1.5, 3.9, 5.2),
        [
            (f"{g['average']:.1f}%", 30, True, INK),
            b("average cost of sending US$200 in 2025 Q3", 15),
            (f"{change['change_pts']['total']:+.1f} points".replace("-", "−"), 30, True, INK),
            b(
                f"change in cost since 2011, in the {change['corridors']} corridors seen at both ends",
                15,
            ),
            (f"{g['median']:.1f}%", 30, True, INK),
            b("median cost: a few very expensive services lift the average", 15),
            (f"{f['fx_share_2011']:.0f}% to {g['fx_share']:.0f}%", 30, True, INK),
            b("exchange-rate share of total cost, 2011 to 2025 Q3", 15),
        ],
        gap=6,
    )

    x = d.slide(
        "The UK's cost is mostly margin, Germany's mostly fee",
        "Average of corridor averages. Many euro corridors pay out in euros, so no margin applies, which lowers Germany's FX share. The UK lead is the argument for showing customers the total, not the fee.",
    )
    d.chart(
        x,
        (0.5, 1.5, 6.4, 5.2),
        XL_CHART_TYPE.COLUMN_STACKED,
        ["United Kingdom", "Germany", "Other senders"],
        [
            ("Fee", [m["fee"] for m in (uk, de, f.market("Other"))], FEE),
            ("FX margin", [m["fx"] for m in (uk, de, f.market("Other"))], FX),
        ],
        "Fee and FX margin for UK, German and other senders",
        gap=70,
    )
    gaps = f["uk_germany_gaps"][:6]
    d.text(
        x,
        (7.2, 1.6, 5.5, 0.4),
        [h("Widest gaps to the three cheapest, latest survey", 15)],
    )
    d.table(
        x,
        (7.2, 2.05, 5.5, 3),
        ["Corridor", "Typical", "Three cheapest", "On US$200"],
        [
            [
                r["corridor_name"].replace("United Kingdom", "UK").replace(", The", ""),
                f"{r['typical_provider_pct']:.1f}%",
                f"{r['best_three_pct']:.1f}%",
                f"US${r['gap_usd_per_200']:.2f}",
            ]
            for r in gaps
        ],
        [2.4, 0.95, 1.05, 1.1],
    )
    d.text(
        x,
        (7.2, 5.2, 5.5, 1.4),
        [
            b(
                f"Averages: UK {uk['average']:.1f}%, Germany {de['average']:.1f}%, others {f.market('Other')['average']:.1f}%. Gaps are potential savings.",
                14,
            )
        ],
    )

    cheap = [p["provider_name"] for p in f["providers"][:3]]
    x = d.slide(
        f"On the same routes, {cheap[0]}, {cheap[1]} and {cheap[2]} price lowest",
        "Each bar is the provider's middle corridor, compared with the median provider there. Coverage is survey coverage, not market share. Negative is cheaper.",
    )
    prov = f["providers"]
    d.chart(
        x,
        (0.5, 1.5, 6.6, 5.3),
        XL_CHART_TYPE.BAR_CLUSTERED,
        [p["provider_name"] for p in prov],
        [("Points against the median provider", [round(p["premium"], 2) for p in prov], FEE)],
        "Price against the median provider by provider",
        number="+0.0;−0.0;0.0",
    )
    d.text(
        x,
        (7.5, 1.7, 5.2, 5),
        [
            h("Who is expensive"),
            b(
                f"Banks cost **{bank['mean_gap_pts']:.1f} points** more than money transfer operators in the same corridor (95% interval {ci(bank['mean_ci95'])}).",
                16,
            ),
            b(
                f"Digital transfers cost **{abs(digital['mean_gap_pts']):.1f} points** less than others ({ci([abs(v) for v in reversed(digital['mean_ci95'])])}).",
                16,
            ),
            h("What this does not show"),
            b(
                "These are differences between services, not proof of what causes them. The first three are too close to rank. The chart covers providers seen in at least 20 corridors.",
                16,
            ),
        ],
    )

    moved = [r for r in f["provider_history"]["matched_change"] if "gap_now" in r and r["matched"] >= 30]  # fmt: skip
    lead = next(r for r in moved if r["provider"] == "Wise")
    x = d.slide(
        "Wise's lead shrank by two thirds as the market caught up",
        "Same corridors in both periods, so a change in where the provider works cannot explain it. Wise's own price hardly moved. A provider missing from the survey is not read as leaving the market.",
    )
    d.text(x, (0.6, 1.5, 7, 0.35), [("Points against the median provider in the same corridors. Negative is cheaper.", 14, False, MUTED)])  # fmt: skip
    d.chart(
        x, (0.5, 1.9, 7.2, 4.9), XL_CHART_TYPE.BAR_CLUSTERED, [r["provider"] for r in moved],
        [("2017", [round(r["gap_before"], 2) for r in moved], GREY), ("Latest four surveys", [round(r["gap_now"], 2) for r in moved], FEE)],
        "Gap to the median provider in matched corridors, 2017 and now", number="+0.0;−0.0;0.0", overlap=-5, gap=60,
    )  # fmt: skip
    stay = f["provider_history"]["staying_cheap"]
    d.text(
        x,
        (8.1, 1.9, 4.6, 4.8),
        [
            (f"{abs(lead['gap_before']):.1f} to {abs(lead['gap_now']):.1f}", 34, True, INK),
            b(f"points: Wise's lead in the same {lead['matched']} corridors", 15),
            (f"{stay['top_three_kept']:.0f}%", 34, True, INK),
            b("of top-three places are still held a year later", 15),
            h("No trade-off found", 15),
            b(
                "Fee cuts are not followed by wider exchange-rate margins more often than usual.",
                15,
            ),
        ],
        gap=5,
    )

    x = d.slide(
        f"The lowest-fee provider cost more in {f['fee_only']['200']['affected']} of {f['fee_only']['200']['markets']} corridors",
        "We compare at least four providers per corridor. The extra cost is the gap between the lowest-fee and cheapest providers where they differ. No customer choices were observed. Wise climbs when the margin is counted; Xoom and WorldRemit fall.",
    )
    names = [
        p
        for p in prov
        if p["provider_name"] in ("Wise", "Western Union", "Remitly", "WorldRemit", "Xoom")
    ]
    names.sort(key=lambda p: p["rank_on_total"] - p["rank_on_fee"])
    d.chart(
        x,
        (0.5, 1.9, 7.2, 4.9),
        XL_CHART_TYPE.BAR_CLUSTERED,
        [p["provider_name"] for p in names],
        [
            ("Average rank on fee", [p["rank_on_fee"] for p in names], GREY),
            ("Average rank on total cost", [p["rank_on_total"] for p in names], FEE),
        ],
        "Average rank on fee and on total cost",
        number="0.0",
        overlap=-5,
        gap=60,
    )
    d.text(
        x,
        (0.6, 1.5, 7, 0.35),
        [("Average rank among providers in the same corridor. 1 is cheapest.", 14, False, MUTED)],
    )
    d.text(
        x,
        (8.1, 1.9, 4.6, 4.8),
        [
            (f"{f['fee_only']['200']['pct_markets_fee_misleads']:.1f}%", 34, True, INK),
            b("of eligible corridors at US$200 (4+ providers)", 15),
            (f"US${f['fee_only_when_misled']['extra_usd']:.2f}", 34, True, INK),
            b(
                "potential extra cost on US$200 in those corridors, from choosing on the fee alone",
                15,
            ),
            (f"{f['fee_only']['500']['pct_markets_fee_misleads']:.1f}%", 34, True, INK),
            b("of eligible corridors at US$500 (4+ providers)", 15),
        ],
        gap=5,
    )

    x = d.slide(
        "Germany to China leads, and even its cheapest providers are dear",
        "Holds = share of 5,000 random weightings that put the corridor in the top 20. Room to undercut means even the three cheapest are expensive. Elsewhere lower-priced alternatives already exist, and who can and does use them needs research.",
    )
    d.table(
        x,
        (0.6, 1.55, 12.1, 5),
        ["Corridor", "Typical", "Three cheapest", "Providers", "Holds", "Route", "Compliance"],
        [
            [
                r["corridor_name"],
                f"{r['cost_level_pct']:.1f}%",
                f"{r['best_three_cost_pct']:.1f}%",
                f"{r['provider_count']:.0f}",
                f"{100 * r['random_weight_top20_share']:.0f}%",
                r["route"],
                "Review first" if r["needs_compliance_review"] else "Standard",
            ]
            for r in f["shortlist"]
        ],
        [3.6, 1.1, 1.5, 1.1, 0.9, 2.5, 1.4],
        size=13,
        row_height=0.385,
    )
    d.text(
        x,
        (0.6, 6.3, 12.1, 0.6),
        [
            b(
                "Averages of the last four surveys. All eleven stay in the top 20 under at least three of our four strategies and most random weightings (Holds). No UK corridor does; the best is UK to Rwanda. Compliance is a first screen, not a legal opinion.",
                14,
            )
        ],
    )

    x = d.slide(
        "Tested on the past, the score beat chance but not cost alone",
        "The rules of the test were fixed before any result was calculated. Use cost to screen. Use the other factors to choose among what is left. A hit means prices stayed open, not that anyone made money.",
    )
    rules = ["Customer affordability", "Cost alone", "Customer gap alone", "Evidence-led", "Equal weights", "Price spread alone", "Chance"]  # fmt: skip
    d.text(x, (0.6, 1.5, 7, 0.35), [("Share of the 20 picked corridors still open a year later, 2015 to 2024.", 14, False, MUTED)])  # fmt: skip
    d.chart(
        x, (0.5, 1.9, 7.2, 4.9), XL_CHART_TYPE.BAR_CLUSTERED, rules, [("Still open a year later", [round(f.rule(r), 1) for r in rules], bare(design.BLUE_GREY))],
        "Share of picked corridors still open a year later, by rule", number='0"%"', points={1: FEE, 3: AMBER, 6: GREY},
    )  # fmt: skip
    d.text(
        x,
        (8.1, 1.9, 4.6, 4.8),
        [
            h("What to do with it"),
            b(f"Screen on cost first. Affordability scored {f.exact('Customer affordability')} against {f.exact('Cost alone')}, which is not a clear difference, and it needs weights.", 16),
            h("What it means here"),
            b(f"Germany to China is {china['rank_on_cost_alone']}th of {f['opportunity']['eligible_corridors']} on cost alone, so it passes the simpler test too.", 16),
            h("Limit"),
            b("Open: a year later, still in the most expensive quarter, with a wide gap to the three cheapest. It says nothing about demand.", 16),
        ],
    )  # fmt: skip

    x = d.slide(
        f"Cutting US${2 * k['current_price_pct']:.0f} to US${2 * k['proposed_price_pct']:.0f} would need {100 * k['extra_volume_needed']:.0f}% more transfers",
        "Illustrative only. Costs and volume are assumptions. The point is the hurdle: nothing in the survey says demand would respond by this much.",
    )
    d.chart(
        x,
        (0.5, 1.9, 6.6, 4.6),
        XL_CHART_TYPE.COLUMN_CLUSTERED,
        ["Price to the customer", "Variable cost", "Contribution"],
        [
            ("Current price", [7, 2.5, k["current_contribution"]], GREY),
            ("Proposed price", [5, 2.5, k["proposed_contribution"]], AMBER),
        ],
        "Price, cost and contribution per transfer",
        number='"US$"0.00',
        overlap=-5,
        gap=70,
    )
    d.text(
        x,
        (0.6, 1.5, 6.5, 0.35),
        [("ILLUSTRATIVE ASSUMPTIONS. Per US$200 transfer.", 14, True, AMBER_TEXT)],
    )
    d.text(
        x,
        (7.5, 1.9, 5.2, 4.6),
        [
            h("What the model says"),
            b(f"The customer's price falls by US${k['saving_per_transfer']:.2f} a transfer.", 16),
            b(
                f"Contribution per transfer falls from US${k['current_contribution']:.2f} to US${k['proposed_contribution']:.2f}.",
                16,
            ),
            b(f"Break-even rises to {k['proposed_break_even']:,.0f} transfers a month.", 16),
            h("What it does not say"),
            b(
                "That volume would rise. Replace the assumed costs and volumes with company figures before using it.",
                16,
            ),
        ],
    )

    x = d.slide(
        "Four limits could change these conclusions",
        "Be direct about the limits. The shrunken amount point is the most important technical one, because it changes a headline the World Bank itself publishes.",
    )
    ssa = f.region("Sub-Saharan Africa")
    items = [
        (
            "No demand data",
            "We know prices, not how much money moves. An expensive corridor may be tiny.",
        ),
        ("Old prices", "The latest survey is 2025 Q3. Check prices by hand before acting."),
        (
            "Shrunken amounts",
            f"Inflation has cut the real value of some survey amounts. Africa's {ssa['published_pct']:.1f}% becomes 6.0% to 7.8% on amounts really near US$200.",
        ),
        (
            "Entry may not cut prices",
            "Corridors with more providers are cheaper. Whether a new provider makes a corridor cheaper is not settled.",
        ),
    ]
    for i, (title, text) in enumerate(items):
        left, top = 0.6 + (i % 2) * 6.15, 1.65 + (i // 2) * 2.55
        d.panel(x, (left, top, 5.95, 2.35))
        d.text(x, (left + 0.3, top + 0.28, 5.35, 1.9), [h(title, 19), b(text, 16)])

    x = d.slide(
        "Recommendation: investigate Germany to China first",
        "Ask for the decision: approve a short investigation, name owners, and choose the strategy, because the UK shortlist depends on it.",
        dark=True,
    )
    steps = [
        ("Product", "Collect current prices in the corridor by hand, on one day"),
        ("Commercial", "Estimate yearly transfers, and choose the aim: affordability or growth"),
        ("Compliance", "Confirm licences and payout partners for Germany to China"),
        ("Finance", "Put our own costs and volumes into the Excel model"),
    ]
    for i, (owner, text) in enumerate(steps):
        d.text(x, (0.6, 1.95 + i * 0.95, 2.4, 0.6), [(owner, 22, True, "F0B27A")])
        d.text(x, (3.0, 1.98 + i * 0.95, 9.6, 0.6), [(text, 20, False, "FFFFFF")])
    d.text(
        x,
        (0.6, 6.0, 12, 0.9),
        [
            (
                f"This is not approval to enter the market. Why this corridor: over four surveys, {china['cost_level_pct']:.1f}% at a typical provider, {china['best_three_cost_pct']:.1f}% even at the three cheapest, and in the top 20 under {100 * china['random_weight_top20_share']:.0f}% of random weightings.",
                16,
                False,
                "D5DEE9",
            )
        ],
    )
    SLIDES.mkdir(parents=True, exist_ok=True)
    path = SLIDES / "Management_Presentation.pptx"
    d.p.save(path)
    to_pdf(path)


def load_facts() -> Facts:
    return Facts(json.loads((RESULTS_DIR / "facts.json").read_text(encoding="utf-8")))


def run() -> None:
    f = load_facts()
    images = charts(f)
    memo(f)
    decision(f)
    findings(f, images)
    slides(f)
    log.info("wrote memo, findings report and presentation")


if __name__ == "__main__":
    run()
