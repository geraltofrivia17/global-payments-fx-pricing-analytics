"""Write reports/Executive_Report.pdf: the findings as a document, for readers without Power BI.

A dashboard exported to PDF keeps its filters and buttons, which do nothing on paper. This report uses
the same result files, shows every table in full and needs no interaction. Chrome or Edge prints it.
"""

from __future__ import annotations

import html
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from .config import HEADLINE_LABEL, ROOT, get_logger
from .design import (
    AMBER,
    AMBER_SOFT,
    AMBER_TEXT,
    BLUE_GREY,
    FEE,
    FONT,
    FX,
    GERMANY,
    GREY,
    LINE,
    MUTED,
    NAVY,
    OTHERS,
    PAGE,
    SOFT,
    SOURCE,
    TEXT,
    UK,
)  # fmt: skip
from .documents import Facts, load_facts
from .stats import query

log = get_logger("static_report")
TARGET = ROOT / "reports" / "Executive_Report.pdf"
e = html.escape

CSS = f"""
@page {{ size: 297mm 210mm; margin: 0; }}
* {{ box-sizing: border-box; margin: 0; }}
body {{ font: 13.5px/1.5 "{FONT}", "Open Sans", Arial, sans-serif; color: {TEXT}; -webkit-print-color-adjust: exact; print-color-adjust: exact; }}
.page {{ width: 1122px; height: 793px; position: relative; padding: 78px 48px 46px; break-after: page; overflow: hidden; background: #fff; }}
.page:last-child {{ break-after: auto; }}
.band {{ position: absolute; inset: 0 0 auto 0; height: 44px; background: {NAVY}; color: #fff; display: flex; justify-content: space-between; align-items: center; padding: 0 48px; font-size: 13px; }}
.band b {{ font-weight: 600; font-size: 14px; }} .band span {{ color: #C9D4E3; }}
h1 {{ font-size: 25px; line-height: 1.25; color: {NAVY}; font-weight: 600; margin-bottom: 4px; }}
h2 {{ font-size: 15.5px; color: {NAVY}; font-weight: 600; margin-bottom: 2px; }}
.lead {{ color: {MUTED}; font-size: 14px; margin-bottom: 18px; }}
.sub {{ color: {MUTED}; font-size: 12px; margin-bottom: 6px; }}
.row {{ display: flex; gap: 30px; }} .row > * {{ flex: 1; min-width: 0; }}
.facts {{ display: flex; background: {PAGE}; margin-bottom: 22px; }} .facts > div {{ flex: 1; padding: 13px 18px 14px; border-left: 1px solid #fff; }}
.facts b {{ display: block; font-size: 29px; line-height: 1.2; color: {NAVY}; font-weight: 600; }} .facts i {{ font-style: normal; display: block; color: {TEXT}; font-weight: 600; font-size: 13px; }} .facts span {{ display: block; color: {MUTED}; font-size: 12px; line-height: 1.4; }}
table {{ border-collapse: collapse; width: 100%; font-size: 12.5px; }} th {{ text-align: right; font-weight: 600; color: {NAVY}; border-bottom: 1.5px solid {FEE}; padding: 5px 8px; vertical-align: bottom; line-height: 1.25; }}
td {{ text-align: right; padding: 4.6px 8px; border-bottom: 1px solid {LINE}; font-variant-numeric: tabular-nums; }} .l {{ text-align: left; }}
tr.on td {{ background: {SOFT}; font-weight: 600; color: {NAVY}; }}
.foot {{ position: absolute; left: 48px; right: 48px; bottom: 16px; display: flex; justify-content: space-between; color: {MUTED}; font-size: 10.5px; }}
.box {{ background: {PAGE}; padding: 14px 18px; }} .dark {{ background: {NAVY}; color: #D5DFEA; padding: 20px 24px; }} .dark h2 {{ color: #fff; font-size: 17px; margin-bottom: 8px; }} .dark b {{ color: #fff; font-weight: 600; }}
.warm {{ background: {AMBER_SOFT}; padding: 14px 18px; }} .tag {{ font-size: 11.5px; font-weight: 600; letter-spacing: .02em; color: {FEE}; }} .tag.a {{ color: {AMBER_TEXT}; }}
td:first-child, th:first-child, td.l {{ white-space: nowrap; }} .big {{ font-size: 14.8px; }} .top {{ align-items: flex-start; }}
p + p {{ margin-top: 8px; }} li + li {{ margin-top: 5px; }} ul {{ padding-left: 18px; }} ol {{ padding-left: 20px; }} p b, li b {{ color: {NAVY}; font-weight: 600; }} .dark p b {{ color: #fff; }}
svg {{ display: block; width: 100%; height: auto; overflow: visible; }} svg text {{ font-size: 12px; fill: {TEXT}; }} .key span {{ margin-right: 16px; font-size: 12px; }} .key i {{ display: inline-block; width: 10px; height: 10px; margin-right: 5px; }}
"""


def minus(value: float, digits: int = 1, plus: bool = False) -> str:
    text = f"{value:+.{digits}f}" if plus else f"{value:.{digits}f}"
    if not float(text):
        text = text.lstrip("+-")
    return text.replace("-", "\u2212")


# ------------------------------------------------------------------ charts as plain SVG
def bars(rows, width=480, label=170, height=21, digits=1, suffix="%", colour=FEE, marks=None, signed=False):  # fmt: skip
    """rows: (name, value). marks: {name: colour} for the bars a chart is about."""
    low, high = min(0, *(v for _, v in rows)), max(v for _, v in rows)
    room = width - label - (96 if low < 0 else 52)
    scale = room / (high - low or 1)
    zero = label + (46 if low < 0 else 0) - low * scale
    out = []
    for i, (name, v) in enumerate(rows):
        y, size = i * height, abs(v) * scale
        x = zero - size if v < 0 else zero
        fill = (marks or {}).get(name, colour)
        text = minus(v, digits, signed) + suffix
        at = f'x="{x - 6:.1f}" text-anchor="end"' if v < 0 else f'x="{x + size + 6:.1f}"'
        out.append(f'<text x="{label - 8 if low >= 0 else label - 2}" y="{y + height * 0.68:.1f}" text-anchor="end">{e(name)}</text><rect x="{x:.1f}" y="{y + 3}" width="{max(size, 0.6):.1f}" height="{height - 6}" fill="{fill}"/><text {at} y="{y + height * 0.68:.1f}" style="fill:{NAVY}">{text}</text>')  # fmt: skip
    return f'<svg viewBox="0 0 {width} {len(rows) * height}">{"".join(out)}</svg>'


def stacked(rows, width=480, label=190, height=26, digits=1):
    """rows: (name, fee, margin). Every part and every total carries its number."""
    scale = (width - label - 60) / max(a + b for _, a, b in rows)
    out = []
    for i, (name, a, b) in enumerate(rows):
        y, first, second = i * height, a * scale, b * scale
        mid = y + height * 0.66
        out.append(f'<text x="{label - 8}" y="{mid:.1f}" text-anchor="end">{e(name)}</text><rect x="{label}" y="{y + 3}" width="{first:.1f}" height="{height - 6}" fill="{FEE}"/><rect x="{label + first + 1:.1f}" y="{y + 3}" width="{second:.1f}" height="{height - 6}" fill="{FX}"/>')  # fmt: skip
        for start, size, v in ((label, first, a), (label + first, second, b)):
            if size > 30:
                out.append(f'<text x="{start + size / 2:.1f}" y="{mid:.1f}" text-anchor="middle" style="fill:#fff">{v:.{digits}f}</text>')  # fmt: skip
        out.append(f'<text x="{label + first + second + 7:.1f}" y="{mid:.1f}" style="fill:{NAVY};font-weight:600">{a + b:.{digits}f}%</text>')  # fmt: skip
    return f'<svg viewBox="0 0 {width} {len(rows) * height}">{"".join(out)}</svg>'


def lines(labels, series, width=520, height=210, low=0.0, high=10.0, step=5.0, every=8, suffix="%", right=118):  # fmt: skip
    """series: (name, values, colour, dashed). Each line is named at its end, spaced so names never touch."""
    w, h = width - 34 - right, height - 26
    x = lambda i: 34 + w * i / (len(labels) - 1)  # noqa: E731
    y = lambda v: 6 + h * (high - v) / (high - low)  # noqa: E731
    out, v = [], low
    while v <= high + 1e-9:
        out.append(f'<line x1="34" x2="{34 + w}" y1="{y(v):.1f}" y2="{y(v):.1f}" stroke="{LINE}"/><text x="28" y="{y(v) + 4:.1f}" text-anchor="end" style="fill:{MUTED}">{minus(v, 0)}{suffix}</text>')  # fmt: skip
        v += step
    out += [f'<text x="{x(i):.1f}" y="{height - 2}" text-anchor="middle" style="fill:{MUTED}">{e(labels[i])}</text>' for i in range(0, len(labels), every)]  # fmt: skip
    ends = []
    for name, values, colour, dashed in series:
        path = " ".join(f"{'M' if i == 0 else 'L'}{x(i):.1f},{y(p):.1f}" for i, p in enumerate(values) if p is not None)  # fmt: skip
        out.append(f'<path d="{path}" fill="none" stroke="{colour}" stroke-width="2"{" stroke-dasharray=" + chr(34) + "5 4" + chr(34) if dashed else ""}/>')  # fmt: skip
        ends.append([y(values[-1]) + 4, f"{name} {minus(values[-1])}", colour])
    ends.sort()
    for above, below in zip(ends, ends[1:], strict=False):
        below[0] = max(below[0], above[0] + 15)
    out += [f'<text x="{40 + w}" y="{at:.1f}" style="fill:{colour if colour != OTHERS else MUTED};font-weight:600">{e(text)}</text>' for at, text, colour in ends]  # fmt: skip
    return f'<svg viewBox="0 0 {width} {height}">{"".join(out)}</svg>'


def mean(rows) -> float:
    return sum(v for _, v in rows) / len(rows)


def table(header, rows, left=(0,), on=()):
    cell = lambda tag, i, v: f"<{tag}{' class=l' if i in left else ''}>{e(str(v))}</{tag}>"  # noqa: E731
    head = "".join(cell("th", i, v) for i, v in enumerate(header))
    body = "".join(f"<tr{' class=on' if r in on else ''}>" + "".join(cell("td", i, v) for i, v in enumerate(row)) + "</tr>" for r, row in enumerate(rows))  # fmt: skip
    return f"<table><tr>{head}</tr>{body}</table>"


def facts_strip(items):
    return '<div class="facts">' + "".join(f"<div><i>{e(a)}</i><b>{e(b)}</b><span>{e(c)}</span></div>" for a, b, c in items) + "</div>"  # fmt: skip


KEY = f'<p class="key"><span><i style="background:{FEE}"></i>Fee</span><span><i style="background:{FX}"></i>Exchange-rate margin</span></p>'


# ------------------------------------------------------------------ pages
def pages(f: Facts) -> list[tuple[str, str]]:
    g, s = f["global"]["200"], f["statistics"]
    cov, china = f["coverage"], f.corridor("Germany to China")
    change = s["change_since_2011"]["all_matched_corridors"]
    bank, digital = f.paired("bank_minus_mto_at_200"), f.paired("digital_minus_not_digital_at_200")
    like = f.region("All regions")["like_for_like_pct"]
    trend = f["trend"]
    quarter = [t["period_label"][:4] for t in trend]
    uk, de, other = (f.market(n) for n in ("United Kingdom", "Germany", "Other"))
    k = f["scenario"]
    newest = next(r for r in f["uk_germany_gaps"] if r["corridor_name"] == "Germany to China")["typical_provider_pct"]  # fmt: skip
    out = []

    out.append(("Summary", f"""
<h1>Sending US$200 abroad cost {g["average"]:.1f}% on average in {HEADLINE_LABEL}, and fees alone could mislead</h1>
<p class="lead">{cov["services"]:,} surveyed services in {cov["corridors"]} corridors. The company and its decision are hypothetical. The prices are real, from a past survey. They are not current market prices.</p>
{facts_strip([("Average cost", f"{g['average']:.2f}%", "Every surveyed service counted once. The World Bank's published basis."), ("Median cost", f"{g['median']:.2f}%", "Half of services cost less than this."), ("Like-for-like cost", f"{like:.2f}%", "Only amounts still worth about US$200 today."), ("UN target", "3.00%", "Goal for the global average by 2030.")])}
<div class="row big"><div style="flex:1.45"><h2>What the data shows</h2><ol>
<li><b>The lowest-fee provider cost more overall in {f["fee_only"]["200"]["affected"]} of {f["fee_only"]["200"]["markets"]} corridors ({f["fee_only"]["200"]["pct_markets_fee_misleads"]:.1f}%).</b> Each had at least four providers. The potential extra cost in those {f["fee_only"]["200"]["affected"]} corridors averaged US${f["fee_only_when_misled"]["extra_usd"]:.2f}.</li>
<li><b>Fees fell. Exchange-rate margins did not.</b> In the {change["corridors"]} corridors surveyed in both 2011 and 2025, cost fell {abs(change["change_pts"]["total"]):.1f} points, almost all of it fees.</li>
<li><b>Banks charge most.</b> In the same corridor they cost {bank["mean_gap_pts"]:.1f} points more than money transfer operators. Digital transfers cost {abs(digital["mean_gap_pts"]):.1f} points less than others.</li>
<li><b>Germany and the UK are cheaper than other senders.</b> Their corridors average {de["average"]:.1f}% and {uk["average"]:.1f}%, against {other["average"]:.1f}% elsewhere.</li>
<li><b>A simple rule beats our score.</b> Tested on ten past years, ranking corridors on cost alone found lasting price gaps more often than a weighted score.</li></ol></div>
<div class="dark"><h2>Recommendation: investigate Germany to China</h2><p>Over the last four surveys a typical provider charged <b>{china["cost_level_pct"]:.1f}%</b>, and the three cheapest averaged <b>{china["best_three_cost_pct"]:.1f}%</b>. It ranks {china["rank_on_cost_alone"]}th of {f["opportunity"]["eligible_corridors"]} corridors on cost alone and first under our evidence-led weights.</p>
<p>This is a recommendation to investigate. <b>Market entry is not approved or proposed.</b> Demand, licences, payout partners and costs are not in this data.</p><p><b>First steps:</b> collect prices again on one day, find out how much is sent each year, and take legal advice on licences at both ends.</p></div></div>"""))  # fmt: skip

    regions = sorted((r for r in f["shrunken_amounts"] if r["receiving_region"] != "All regions"), key=lambda r: -r["published_pct"])  # fmt: skip
    total, fee, fx = (f["regression"]["same_service_trend"][n] for n in ("total", "fee", "fx"))
    out.append(("Cost over time", f"""
<h1>The average fell from {trend[0]["average"]:.1f}% to {g["average"]:.1f}%, but services cut their own prices far less</h1>
<p class="lead">Three ways to measure the change give three answers, because the survey itself changed.</p>
<div class="row"><div style="flex:1.35"><h2>Cost of sending US$200, all surveyed services</h2>{lines(quarter, [("Average", [t["average"] for t in trend], NAVY, False), ("Median", [t["median"] for t in trend], FEE, False), ("UN target", [3.0] * len(trend), GREY, True)], 590, 262, every=9)}</div>
<div><h2>Average cost by receiving region</h2><p class="sub">Published basis, and the same for amounts still worth about US$200</p>{table(["Receiving region", "Published", "Like-for-like"], [[r["receiving_region"], f"{r['published_pct']:.1f}%", f"{r['like_for_like_pct']:.1f}%"] for r in regions])}<p class="sub" style="margin-top:8px">Inflation has shrunk some surveyed amounts, so fixed fees look larger than they are. This explains part of Sub-Saharan Africa's figure.</p></div></div>
<h2 style="margin-top:22px">Why the answers differ</h2>
{table(["Basis", "Population", "From", "To", "Change", "Fee", "Margin"], [
    ["All surveyed services since 2011 Q1", f"{cov['corridors_ever']} corridors, as surveyed each quarter", f"{trend[0]['average']:.2f}%", f"{g['average']:.2f}%", minus(g["average"] - trend[0]["average"], 2, True), minus(g["fee"] - trend[0]["fee"], 2, True), minus(g["fx"] - trend[0]["fx"], 2, True)],
    ["Same corridors since 2011 Q1", f"{change['corridors']} corridors surveyed at both ends", f"{change['average_2011q1']:.2f}%", f"{change['average_2025q3']:.2f}%", *(minus(change["change_pts"][n], 2, True) for n in ("total", "fee", "fx"))],
    ["Same services since 2016 Q2", f"{f['regression']['same_service_trend']['services']:,} services, each compared with itself", "", "", *(minus(n["same_service_change"]["estimate"], 2, True) for n in (total, fee, fx))],
], left=(0, 1))}<p class="sub" style="margin-top:8px">Changes are in percentage points. The first row is the one shown as a waterfall in the Power BI report. Parts are rounded separately.</p>"""))  # fmt: skip

    types = [(t["segment"], t["fee"], t["fx"]) for t in f["provider_types"]]
    fee_rows = [[f"US${a}", f"{f['global'][a]['average']:.2f}%", f"{f['global'][a]['fee']:.2f}%", f"{f['global'][a]['fx']:.2f}%", f"{f['global'][a]['fx_share']:.0f}%", f"{f['fee_only'][a]['pct_markets_fee_misleads']:.1f}%"] for a in ("200", "500")]  # fmt: skip
    cost = 2 * g["average"]
    low_fee = [[p["provider_name"], p["provider_type"].replace("Money transfer operator", "MTO").replace("Bank and MTO partnership", "Bank with MTO"), f"{p['avg_lowest_fee_pct']:.1f}%", f"{p['avg_fx_margin_pct']:.1f}%", f"{p['avg_rank_on_fee']:.1f}", f"{p['avg_rank_on_total']:.1f}"] for p in f["cheap_fee_wide_margin"][:7]]  # fmt: skip
    out.append(("Fee and exchange-rate margin", f"""
<h1>Sending US$200 cost US${cost:.2f} on average, and US${2 * g["fx"]:.2f} of it sat in the exchange rate</h1>
<p class="lead">The fee is shown to the customer. The margin is the gap between the interbank rate and the rate the customer gets.</p>
{facts_strip([("Total cost", f"US${cost:.2f}", "Average on US$200. Parts are rounded separately and can miss the total by a cent."), ("Explicit fee", f"US${2 * g['fee']:.2f}", f"{g['fee']:.2f}% of the amount."), ("Exchange-rate margin", f"US${2 * g['fx']:.2f}", f"{g['fx']:.2f}% of the amount."), ("Margin's share of cost", f"{g['fx_share']:.0f}%", f"{f['fx_share_2011']:.0f}% in 2011.")])}
<div class="row"><div><h2>Cost by type, % (partnerships separate)</h2>{KEY}{stacked(types)}
<h2 style="margin-top:20px">Sending more dilutes the fee, not the margin</h2>{table(["Amount", "Total", "Fee", "Margin", "Margin's share", "Lowest-fee provider dearer¹"], fee_rows)}<p class="sub">¹ Corridors with at least four providers. Ties go to the lower total.</p></div>
<div><h2>Providers that look cheaper on the fee than they are</h2><p class="sub">Average rank among providers in the same corridor, last four surveys. 1 is cheapest. MTO is a money transfer operator.</p>{table(["Provider", "Type", "Lowest fee", "Margin", "Rank on fee", "Rank on total"], low_fee, left=(0, 1))}</div></div>"""))  # fmt: skip

    rank = lambda which: [(r["corridor_name"], r["total_cost_pct"]) for r in f["ranked_corridors"] if r["list"] == which]  # fmt: skip # noqa: E731
    focus = {m: [t["average"] for t in f["focus_trend"] if t["focus_market"] == m] for m in ("United Kingdom", "Germany", "Other")}  # fmt: skip
    labels = [t["period_label"][:4] for t in f["focus_trend"] if t["focus_market"] == "Germany"]
    markets = [[n, m["corridors"], f"{m['average']:.2f}%", f"{m['fee']:.2f}%", f"{m['fx']:.2f}%", f"{m['providers']:.1f}", f"US${2 * m['gap']:.2f}"] for n, m in (("United Kingdom", uk), ("Germany", de), ("Other senders", other))]  # fmt: skip
    out.append(("Corridors", f"""
<h1>The ten most expensive corridors average {mean(rank("Most expensive")):.1f}%, the ten cheapest {mean(rank("Least expensive")):.1f}%</h1>
<p class="lead">US$200, {HEADLINE_LABEL}. Ranked corridors have four or more providers and an amount still worth about US$200.</p>
<div class="row"><div><h2>Ten most expensive</h2>{bars(rank("Most expensive"), label=215, digits=2)}</div><div><h2>Ten cheapest</h2>{bars(rank("Least expensive"), label=215, digits=2)}</div></div>
<div class="row" style="margin-top:24px"><div><h2>The UK and Germany against other senders</h2><p class="sub">Each corridor counts once. Potential saving is the typical provider less the average of the three cheapest, on US$200.</p>{table(["Sent from", "Corridors", "Average", "Fee", "Margin", "Providers", "Potential saving"], markets)}
<p style="margin-top:12px">The totals are nearly equal, but the parts are not. In UK quotes the exchange-rate margin is the larger part. In German quotes the fee is, partly because many euro transfers are paid out in euros.</p></div>
<div><h2>Average corridor cost since 2016</h2>{lines(labels, [("UK", focus["United Kingdom"], UK, False), ("Germany", focus["Germany"], GERMANY, False), ("Others", focus["Other"], OTHERS, False)], 490, 190, 4, 10, 2, 8, right=86)}</div></div>"""))  # fmt: skip

    matrix = query("""select c.sending_region as s, c.receiving_region as r, avg(f.total_cost_pct) as v from fct_transfer_pricing f join dim_corridor c using (corridor_key)
        join dim_date using (period_key) where is_headline_period and is_headline and amount_usd = 200 group by all""")  # fmt: skip
    cells = {(r.s, r.r): r.v for r in matrix.itertuples()}
    senders, receivers = sorted({a for a, _ in cells}), sorted({b for _, b in cells})
    shade = lambda v: f"rgba(31,95,168,{min(max((v - 3) / 14, 0), 1) * 0.55:.2f})"  # noqa: E731
    heat = "<table><tr><th class=l>Sent from</th>" + "".join(f"<th>{e(r)}</th>" for r in receivers) + "</tr>" + "".join(f"<tr><td class=l>{e(a)}</td>" + "".join(f'<td style="background:{shade(cells[a, b])}">{cells[a, b]:.1f}%</td>' if (a, b) in cells else f'<td style="color:{MUTED}">–</td>' for b in receivers) + "</tr>" for a in senders) + "</table>"  # fmt: skip
    gaps = [[r["corridor_name"], r["providers"], f"{r['typical_provider_pct']:.1f}%", f"{r['best_three_pct']:.1f}%", f"US${r['gap_usd_per_200']:.2f}", r["three_cheapest"]] for r in f["uk_germany_gaps"][:8]]  # fmt: skip
    out.append(("Geography", f"""
<h1>Cost depends on where money is sent from, as well as where it goes</h1>
<p class="lead">Average cost of US$200 by sending region (rows) and receiving region (columns), {HEADLINE_LABEL}. Darker is more expensive. A dash means not surveyed.</p>
{heat}<p class="sub" style="margin:8px 0 24px">Transfers from Sub-Saharan Africa look very expensive partly because South Africa's surveyed amount is now worth about US$77. This table uses the published basis and does not adjust for that.</p>
<h2>UK and German corridors with the widest gap to the cheapest providers</h2><p class="sub">Typical is the median provider. Savings are potential, on one US$200 transfer. These are {HEADLINE_LABEL} prices from one survey. The ranking on page 7 averages four surveys, so its figures differ a little.</p>
{table(["Corridor", "Providers", "Typical", "Three cheapest", "Potential saving", "The three cheapest providers"], gaps, left=(0, 5))}"""))  # fmt: skip

    prov = f["providers"]
    moved = [r for r in f["provider_history"]["matched_change"] if "gap_now" in r]
    stay = f["provider_history"]["staying_cheap"]
    near = {r["provider"]: r["gap_ci95"] for r in f["provider_history"]["latest_gaps"]}
    ranges = ", ".join(f"{minus(near[p['provider_name']][0], 1)} to {minus(near[p['provider_name']][1], 1)}" for p in prov[:3])  # fmt: skip
    out.append(("Providers", f"""
<h1>On shared corridors, {prov[0]["provider_name"]}, {prov[1]["provider_name"]} and {prov[2]["provider_name"]} price furthest below the median provider</h1>
<p class="lead">One survey, {HEADLINE_LABEL}, US$200. Each provider is compared only in corridors it serves, through its cheapest offer, and needs at least 20. The first three are too close to rank: their 95% ranges overlap ({ranges}).</p>
<div class="row"><div><h2>Price: how cheap?</h2><p class="sub">Points against the median provider. Left is cheaper.</p>{bars([(p["provider_name"], p["premium"]) for p in prov], 330, 108, 22, 2, "", signed=True)}</div>
<div><h2>Coverage: how widely surveyed?</h2><p class="sub">Corridors in the survey. This is not market share.</p>{bars([(p["provider_name"], p["corridors"]) for p in prov], 330, 116, 22, 0, "", GREY)}</div>
<div><h2>Stability: how steady?</h2><p class="sub">Points of movement over eight surveys. Shorter is steadier.</p>{bars([(p["provider_name"], p["volatility"]) for p in prov], 330, 116, 22, 2, "", GREY)}</div></div>
<div class="row" style="margin-top:22px"><div style="flex:1.5"><h2>How positions changed since 2017</h2><p class="sub">Points against the median provider, only in corridors where the provider was surveyed in both periods</p>{table(["Provider", "Same corridors", "Gap in 2017", "Gap now", "Change in own price", "Change in market price"], [[r["provider"], r["matched"], minus(r["gap_before"], 1, True), minus(r["gap_now"], 1, True), minus(r["price_change"], 1, True), minus(r["market_change"], 1, True)] for r in moved])}</div>
<div class="box"><h2>Reading the table</h2><p><b>Wise's lead shrank as the surveyed market became cheaper.</b> Its own price hardly moved.</p><p><b>Low positions last, up to a point.</b> {stay["top_three_kept"]:.0f}% of top-three places are still held a year later.</p><p>A provider missing from a survey has not necessarily left the market. Columns are middle corridors, so they do not add up exactly.</p></div></div>"""))  # fmt: skip

    short = [[r["corridor_name"], f"{r['cost_level_pct']:.1f}%", f"{r['best_three_cost_pct']:.1f}%", f"US${2 * r['customer_gap_pts']:.2f}", f"{r['provider_count']:.0f}", r["rank_on_cost_alone"], f"{100 * r['random_weight_top20_share']:.0f}%", r["route"].replace("already exist", "exist"), "Review first" if r["needs_compliance_review"] else "Standard"] for r in f["shortlist"]]  # fmt: skip
    rwanda = f.corridor("United Kingdom to Rwanda")
    shares = [r["random_weight_top20_share"] for r in f["shortlist"]]
    also = " and ".join(f"{r['corridor_name']} ({100 * r['random_weight_top20_share']:.0f}%)" for r in f["majority_only"])  # fmt: skip
    out.append(("Corridors to investigate", f"""
<h1>Eleven corridors stay in the top 20 under most weightings and most strategies. Germany to China is the most stable</h1>
<p class="lead">{f["opportunity"]["eligible_corridors"]} of {cov["corridors"]} corridors were scored, with hypothetical weights. The eleven are in the top 20 in {100 * min(shares):.0f}% to {100 * max(shares):.0f}% of 5,000 random weightings.</p>
{table(["Corridor", "Typical provider", "Three cheapest", "Potential saving", "Providers", "Rank on cost alone", "Stays in top 20", "Route", "Compliance"], short, left=(0, 7, 8), on=(0,))}
<div class="row" style="margin-top:20px"><div class="box"><h2>Room to undercut</h2><p>Even the three cheapest providers are expensive. A lower price would undercut them. Whether costs allow one is not known.</p></div>
<div class="box"><h2>Cheap options exist</h2><p>Lower-priced alternatives already exist. Further research is needed to establish their accessibility, customer adoption and competitive appeal.</p></div>
<div class="box"><h2>United Kingdom</h2><p>No UK corridor passes both tests. The best is Rwanda: {rwanda["cost_level_pct"]:.1f}% typical, {rwanda["best_three_cost_pct"]:.1f}% at the three cheapest.</p></div></div>
<p class="sub" style="margin-top:10px">US$200, averages of the last four surveys. {also} also pass 50% of weightings, but only one or two strategies. Compliance is a first screen: "Standard" means the receiving country is on neither the FATF nor the UK sanctions list checked. It is not a legal opinion.</p>"""))  # fmt: skip

    b = f["backtest"]
    rules = ["Customer affordability", "Cost alone", "Customer gap alone", "Evidence-led", "Equal weights", "Price spread alone", "Market expansion", "Chance"]  # fmt: skip
    close = next(r for r in b["against_cost_alone"] if r["rule"] == "Customer affordability")
    plain = BLUE_GREY
    row = {r["rule"]: r for r in b["results"]["all"]}
    best, cost_only, latest = (
        row[r] for r in ("Customer affordability", "Cost alone", "Latest survey's cost")
    )
    share = lambda r: f"{100 * r['hit_rate']:.1f}%"  # noqa: E731
    spread = lambda v: f"{minus(100 * v[0], 1, True)} to {minus(100 * v[1], 1, True)}"  # noqa: E731
    failed, succeeded = close["if_missing_failed"], close["if_missing_succeeded"]
    out.append(("Track record", f"""
<h1>Tested on ten past years, cost alone found lasting price gaps more often than our weighted score</h1>
<p class="lead">Each rule picked 20 corridors a year from 2015 to 2024, using only surveys dated up to that point. The rules of the test were fixed before any result was calculated.</p>
<div class="row"><div><h2>Share of picked corridors still open a year later</h2><p class="sub">Higher is better. Chance is a corridor picked at random.</p>{bars([(r, f.rule(r)) for r in rules], 490, 170, 27, 0, "%", plain, {"Cost alone": FEE, "Evidence-led": AMBER, "Chance": GREY})}
<div class="box" style="margin-top:20px"><h2>What "still open" means</h2><p>Four surveys later, the typical price is still in the most expensive quarter of corridors, and its gap to the three cheapest providers is at or above the middle corridor's. It describes prices. It does not test demand, entry or profit.</p></div></div>
<div><h2>Why recommend cost alone, when affordability scored {f.rule("Customer affordability")}%?</h2>{table(["Rule", "Still open", "Measured", "Share"], [["Customer affordability", best["picks_open"], best["picks_measured"], share(best)], ["Cost alone", cost_only["picks_open"], cost_only["picks_measured"], share(cost_only)]])}
<p class="sub" style="margin:6px 0 8px">The chart shows whole percentages. Before rounding, the gap is {100 * close["difference"]:.1f} points.</p>
<ol><li><b>The gap is not statistically clear.</b> Its 95% interval runs from {spread(close["ci95"])} points. The two lists share {close["picks_in_common"]} of 200 picks.</li><li><b>Cost alone was the benchmark set in advance.</b> Choosing the winner afterwards would reward chance.</li><li><b>It is simpler.</b> It ranks on one observed price and needs no weights.</li></ol>
<p class="sub" style="margin-top:8px">Picks that could not be measured a year later are left out: {200 - best["picks_measured"]} and {200 - cost_only["picks_measured"]} of 200. Counted as closed, the gap is {100 * failed["difference"]:.1f} points ({spread(failed["ci95"])}). Counted as open, {100 * succeeded["difference"]:.1f} ({spread(succeeded["ci95"])}). Cost in the latest survey alone scored {share(latest)}, also not clearly different.</p>
<h2 style="margin-top:14px">What changed as a result</h2><ul style="margin-top:4px"><li>Cost does the screening. The other factors help to choose among what is left.</li><li>Few providers and a large receiving market did not predict lasting price gaps. They are business preferences.</li><li>The weights were left as they were. Changing them to fit the past would hide the result.</li></ul></div></div>"""))  # fmt: skip

    out.append(("Pricing scenario", f"""
<h1>Cutting the price by one percentage point would need {100 * k["extra_volume_needed"]:.0f}% more transfers to earn the same</h1>
<p class="lead">This page rests on assumed costs and volumes. It shows the size of the hurdle, not a forecast.</p>
<div class="row top"><div style="flex:1.25"><p class="tag a">ILLUSTRATIVE ASSUMPTIONS</p><h2>Base case, one US$200 transfer</h2>{table(["", "Current price", "Proposed price"], [["Fee and exchange-rate margin", "US$3.00 + 2.0%", "US$2.00 + 1.5%"], ["Price to the customer", f"US${2 * k['current_price_pct']:.2f} ({k['current_price_pct']:.1f}%)", f"US${2 * k['proposed_price_pct']:.2f} ({k['proposed_price_pct']:.1f}%)"], ["Variable cost", "US$2.50", "US$2.50"], ["Contribution per transfer", f"US${k['current_contribution']:.2f}", f"US${k['proposed_contribution']:.2f}"], ["Contribution a month, after fixed costs of US$60,000", f"US${k['current_operating']:,.0f}", f"US${k['proposed_operating']:,.0f}"], ["Transfers needed to break even", "13,334", f"{k['proposed_break_even']:,.0f}"]])}
<p class="sub" style="margin-top:8px">30,000 transfers a month in both cases. The Excel model lets you change every input.</p></div>
<div class="warm"><h2>How high is the hurdle?</h2><p>The price falls {100 * abs(k["price_change"]):.1f}%, from US${2 * k["current_price_pct"]:.2f} to US${2 * k["proposed_price_pct"]:.2f}. To earn the same, transfers must rise from {k["transfers_now"]:,.0f} to {k["transfers_needed"]:,.0f}: <b>{100 * k["extra_volume_needed"]:.0f}% more</b>.</p>
<p><b>Per 1% of price</b>, the hurdle is not fixed. The first 1% off today's price needs {100 * k["first_percent_needs"]:.1f}% more transfers, and later cuts need more.</p>
<p><b>As an elasticity</b>, the whole cut needs {minus(k["elasticity_needed"], 2)}: ln({1 + k["extra_volume_needed"]:.2f}) \u00f7 ln({1 + k["price_change"]:.3f}). That assumes the same elasticity throughout. It is not 80% \u00f7 {100 * abs(k["price_change"]):.1f}%.</p>
<p>All three say what <b>would be required</b> under assumed costs. None estimates how customers behave. A price survey holds no volumes.</p></div></div>
<div class="row" style="margin-top:26px"><div><p class="tag">OBSERVED PRICES</p><h2>Which benchmark a scenario is compared with</h2>{table(["Benchmark", "Typical provider", "On US$200"], [["Germany to China", f"{china['cost_level_pct'] + 1e-9:.2f}%", f"US${2 * china['cost_level_pct']:.2f}"], [f"Average of the {f['opportunity']['eligible_corridors']} scored corridors", f"{f['scored_benchmark']['200']:.2f}%", f"US${2 * f['scored_benchmark']['200']:.2f}"]])}<p class="sub" style="margin-top:8px">Both are the median provider, averaged over the last four surveys. Corridors whose surveyed amount has been eroded by inflation are left out. The Power BI simulator uses the first when that corridor is selected, and the second when nothing is. The web page and Excel compare with one survey, {HEADLINE_LABEL}, where Germany to China is {newest:.2f}%.</p></div>
<div><h2>Before any investment decision</h2><p>None of these is in the survey:</p><ul><li>How many transfers each corridor carries</li><li>The cost of winning a customer</li><li>Licence, compliance and fraud costs</li><li>Payout partner terms and liquidity</li><li>Prices today: the survey is more than a year old</li></ul></div></div>"""))  # fmt: skip

    rows = [[q["check_name"].replace(" (margin below -5%)", ""), f"{q['flagged']:,.0f}", f"{100 * q['flagged'] / q['tested']:.2f}%"] for q in f["quality"]]  # fmt: skip
    out.append(("Methods and reliability", f"""
<h1>50 of 52 published World Bank figures are reproduced exactly</h1>
<p class="lead">Headline figures are calculated twice, in SQL and again in Python from the original workbook. The two that differ have not been adjusted.</p>
<div class="row"><div><h2>The two that differ</h2>{table(["Figure, 2025 Q1, US$200", "Published", "Rebuilt"], [["Sending to Indonesia", "5.57%", "5.76%"], ["Western Union and MoneyGram index", "5.91%", "5.84%"]])}
<p style="margin-top:8px"><b>Indonesia.</b> The same report prints 32 figures for Indonesia and 31 match. Leaving out the 25 services from the United States gives exactly 5.57%, so they were possibly missed. That is a hypothesis.</p><p><b>The index</b> is unexplained. The published definition does not reproduce it in most quarters. Neither figure is used in a recommendation.</p>
<h2 style="margin-top:18px">Definitions</h2><p><b>Total cost</b> = fee % + exchange-rate margin %.</p><p><b>Margin</b> = (interbank rate \u2212 customer's rate) \u00f7 interbank rate.</p><p><b>Typical provider</b> = the median provider in a corridor, each through its cheapest offer.</p><p><b>Like-for-like</b> keeps amounts really worth US$140 to US$260. The survey fixed local amounts in 2009, and some have lost most of their value.</p></div>
<div><h2>Data quality checks, all {cov["quarters"]} quarters</h2><p class="sub">Flagged prices stay in the data, with their reason. Each figure states which it leaves out.</p>{table(["Check", "Prices flagged", "Share"], rows)}
<h2 style="margin-top:18px">What to keep in mind</h2><ul><li>These are survey quotes, not transactions. There are no volumes, customers, market shares or profits.</li><li>The survey chooses corridors and providers. It is not a random sample.</li><li>Differences between services are associations. They do not show what causes a price.</li><li>The latest survey is {HEADLINE_LABEL}. 2025 Q2 was not collected.</li><li>Independent analysis by Munesh Kumar. Not endorsed by the World Bank or any provider named.</li></ul></div></div>"""))  # fmt: skip
    return out


def browser() -> str | None:
    """Chrome, Chromium or Edge, whichever is installed."""
    names = (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "google-chrome",
        "chromium",
        "chromium-browser",
        "chrome",
        "msedge",
    )
    folders = [os.environ.get(v) for v in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA")]
    windows = [Path(f) / p for f in folders if f for p in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe")]  # fmt: skip
    return next((p for p in (shutil.which(n) for n in names) if p), None) or next((str(p) for p in windows if p.exists()), None)  # fmt: skip


def run() -> None:
    f = load_facts()
    sheets = pages(f)
    body = "".join(
        f'<section class="page"><div class="band"><b>{e(name)}</b><span>Global payments and FX pricing: executive report</span></div>{content}'
        f'<div class="foot"><span>{e(SOURCE)}. Survey prices to {HEADLINE_LABEL}, not current market prices. Hypothetical company.</span><span>{i} of {len(sheets)}</span></div></section>'
        for i, (name, content) in enumerate(sheets, start=1)
    )
    page = f'<!DOCTYPE html><html lang="en-GB"><head><meta charset="utf-8"><title>Global payments and FX pricing: executive report</title><style>{CSS}</style></head><body>{body}</body></html>'
    program = browser()
    if not program:
        log.warning("no Chrome or Edge found, so Executive_Report.pdf was not written")
        return
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "report.html"
        source.write_text(page, encoding="utf-8")
        command = [program, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={folder}/profile", f"--print-to-pdf={TARGET}", source.as_uri()]  # fmt: skip
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            command.insert(1, "--no-sandbox")  # Chrome refuses to start as root otherwise
        subprocess.run(command, check=True, capture_output=True, timeout=120)
    log.info("wrote %s (%s pages)", TARGET.name, len(sheets))


if __name__ == "__main__":
    run()
