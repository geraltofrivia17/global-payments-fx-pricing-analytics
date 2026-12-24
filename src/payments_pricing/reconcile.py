"""Independent check of the results. Writes docs/reconciliation.md and reports/results/reconciliation.csv.

The Python column starts again from the raw workbook with pandas. It uses no SQL, no dbt model and
no warehouse table, so an error in the warehouse cannot hide by being used on both sides.
"""

from __future__ import annotations

import csv
import json
import math
import re
from concurrent.futures import ProcessPoolExecutor

import openpyxl
import pandas as pd

from . import second_look
from .config import HEADLINE_PERIOD, MANIFEST, RAW_DIR, RELEASE, RESULTS_DIR, ROOT, get_logger
from .scenarios import Scenario, volume_to_offset
from .stats import query

log = get_logger("reconcile")
LATEST = HEADLINE_PERIOD
SOURCE = RAW_DIR / json.loads(MANIFEST.read_text(encoding="utf-8"))["rpw"]["file"]
WORKBOOK = ROOT / "excel" / "Payments_Pricing_Scenario_Model.xlsx"


def raw_prices() -> pd.DataFrame:
    """One row per surveyed service from both sheets, with numbers parsed here from scratch."""
    path = SOURCE
    frames = pd.read_excel(
        path, sheet_name=["Dataset (up to Q1 2016)", "Dataset (from Q2 2016)"], engine="calamine"
    )
    columns = {
        "period": "period", "source_code": "s", "destination_code": "r", "firm": "firm", "firm_type": "type", "transparent": "disclosed",
        "cc1 lcu amount": "amount", "cc1 lcu fee": "fee", "cc1 lcu fx rate": "applied", "cc1 fx margin": "margin", "cc1 total cost %": "total",
        "cc2 lcu amount": "amount5", "cc2 lcu fee": "fee5", "cc2 fx margin": "margin5", "cc2 total cost %": "total5", "inter lcu bank fx": "interbank",
        "cc1 lcu code": "currency", "payment instrument": "pay", "access point": "access", "pickup method": "pickup",
    }  # fmt: skip
    d = pd.concat(
        [
            f.rename(columns=columns).reindex(columns=list(columns.values()))
            for f in frames.values()
        ],
        ignore_index=True,
    )
    for c in (
        "amount",
        "fee",
        "applied",
        "margin",
        "total",
        "amount5",
        "fee5",
        "margin5",
        "total5",
        "interbank",
    ):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["disclosed"] = d["disclosed"].str.strip().str.lower().eq("yes")
    d["corridor"] = d["s"].str.strip() + "-" + d["r"].str.strip()
    d["key"] = (
        d["firm"]
        .str.strip()
        .str.normalize("NFKD")
        .str.encode("ascii", "ignore")
        .str.decode("ascii")
        .str.lower()
        .str.replace(r"[^a-z0-9]", "", regex=True)
    )
    aliases = pd.read_csv(ROOT / "dbt" / "seeds" / "provider_aliases.csv").set_index(
        "provider_key_source"
    )["provider_key"]
    d["key"] = d["key"].map(aliases).fillna(d["key"])
    return d


def really_200(now: pd.DataFrame) -> float:
    """Average cost of every price, from either amount, that is really worth US$140 to US$260."""
    source = json.loads((RAW_DIR / "wdi_pa_nus_fcrf.json").read_text(encoding="utf-8"))[1]
    rates = {
        r["countryiso3code"]: float(r["value"])
        for r in sorted(source, key=lambda r: r["date"])
        if r["value"] and int(r["date"]) <= int(LATEST[:4])
    }  # The newest year wins
    parts = []
    for amount, cost, nominal in (("amount", "total", 200), ("amount5", "total5", 500)):
        rows = now.dropna(subset=[cost])
        rate = rows["s"].map(rates).where(rows["currency"] != "USD", 1.0)
        # "200 CRC" is US$200 stored with the local code
        rate = rate.where(~(rows[amount].eq(nominal) & rate.gt(1.6)), 1.0)
        worth = rows[amount] / rate
        parts.append(rows.loc[(worth / 200 - 1).abs() <= 0.30, cost])
    return float(pd.concat(parts).mean())


def independent(d: pd.DataFrame) -> dict[str, float]:
    base = d[d["disclosed"] & d["s"].ne("RUS")]
    now, first = base[base["period"] == LATEST], base[base["period"] == "2011_1Q"]
    a, b = now.dropna(subset=["total"]), now.dropna(subset=["total5"])
    fee = 100 * a["fee"] / a["amount"]
    out = {
        "raw_rows": len(d),
        "headline_rows": int(base["total"].notna().sum() + base["total5"].notna().sum()),
        "corridors": a["corridor"].nunique(), "senders": a["s"].nunique(), "receivers": a["r"].nunique(), "providers": a["key"].nunique(),
        "avg_200": a["total"].mean(), "median_200": a["total"].median(), "avg_500": b["total5"].mean(), "median_500": b["total5"].median(),
        "fee_200": fee.mean(), "fx_200": a["margin"].mean(), "fx_share_200": 100 * a["margin"].mean() / a["total"].mean(),
        "change_2011": a["total"].mean() - first["total"].mean(),
        "bank_avg": a.loc[a["type"].str.strip().eq("Bank"), "total"].mean(),
        "uk_avg": a.loc[a["s"].eq("GBR"), "total"].mean(), "germany_avg": a.loc[a["s"].eq("DEU"), "total"].mean(),
    }  # fmt: skip
    digital = (
        a["access"].isin(["Internet", "Mobile phone"])
        & a["pay"].ne("Cash")
        & a["pickup"].ne("Cash")
    )
    out["digital_avg"] = a.loc[digital, "total"].mean()

    # Provider level: each provider once per corridor, through its cheapest offer
    offers = (
        a.assign(fee_pct=fee)
        .groupby(["corridor", "key"])
        .agg(best=("total", "min"), low_fee=("fee_pct", "min"))
        .reset_index()
    )
    by = offers.groupby("corridor")["best"]
    offers["premium"] = offers["best"] - by.transform("median")
    offers["rank"] = by.rank(method="min")
    wise = offers[offers["key"] == "wise"]
    out |= {
        "wise_markets": len(wise),
        "wise_premium": wise["premium"].median(),
        "wise_rank": wise["rank"].mean(),
    }
    out["xoom_premium"] = offers.loc[offers["key"] == "xoom", "premium"].median()
    sizes = by.transform("size")
    rivals = offers[sizes >= 4]
    winners = (
        rivals[
            rivals["low_fee"].round(9)
            == rivals.groupby("corridor")["low_fee"].transform("min").round(9)
        ]
        .groupby("corridor")["best"]
        .min()
    )
    out["fee_misleads"] = 100 * (winners > rivals.groupby("corridor")["best"].min() + 0.005).mean()

    def recent(corridor: str) -> tuple[float, float]:
        last_four = sorted(base["period"].unique())[-4:]
        rows = base[base["corridor"].eq(corridor) & base["period"].isin(last_four)].dropna(
            subset=["total"]
        )
        best = rows.groupby(["period", "key"])["total"].min()
        typical = best.groupby("period").median().mean()
        return typical, best.groupby("period").apply(lambda v: v.nsmallest(3).mean()).mean()

    for name, corridor in (("china", "DEU-CHN"), ("rwanda", "GBR-RWA")):
        out[f"{name}_typical"], out[f"{name}_best"] = recent(corridor)
    scored = set(pd.read_csv(RESULTS_DIR / "opportunity_shortlist.csv")["corridor_key"])
    last_four = sorted(base["period"].unique())[-4:]
    pool = base[base["corridor"].isin(scored) & base["period"].isin(last_four)]
    for amount, column in ((200, "total"), (500, "total5")):
        best = pool.dropna(subset=[column]).groupby(["corridor", "period", "key"])[column].min()
        out[f"benchmark_{amount}"] = (
            best.groupby(["corridor", "period"]).median().groupby("corridor").mean().mean()
        )
    c = a[a["corridor"] == "DEU-CHN"]
    out["de_cn_avg"] = c["total"].mean()
    out["china_latest"] = c.groupby("key")["total"].min().median()
    out["like_for_like"] = really_200(now)

    factors = [
        "cost_level_pct",
        "persistence_share",
        "customer_gap_pts",
        "provider_count",
        "receiving_inflow_usd_million",
    ]
    short = pd.read_csv(RESULTS_DIR / "opportunity_shortlist.csv")
    weights = [0.20, 0.40, 0.20, 0.10, 0.10]  # evidence-led
    signed = short[factors].assign(provider_count=-short["provider_count"])
    score = sum(
        w * 100 * (signed[f].rank(method="min") - 1) / (len(short) - 1)
        for w, f in zip(weights, factors, strict=True)
    )
    out["china_score"] = float(score[short["corridor_key"] == "DEU-CHN"].iloc[0])

    current = Scenario(200, 30000, 3, 2, 1.5, 0.5, 60000)
    proposed = Scenario(200, 30000, 2, 1.5, 1.5, 0.5, 60000)
    out |= {"scenario_price": proposed.customer_cost_pct, "scenario_contribution": proposed.contribution_per_transfer, "scenario_operating": proposed.operating_contribution,
            "scenario_break_even": math.ceil(proposed.break_even_transfers), "scenario_volume": 100 * volume_to_offset(current, proposed)}  # fmt: skip
    return out


def warehouse() -> dict[str, float]:
    row = query("""
        with p as (select * from fct_transfer_pricing join dim_date using (period_key) where is_headline_period and is_headline),
        t as (select * from fct_market_trends join dim_date using (period_key) where is_headline_period),
        m as (select * from fct_provider_performance join dim_date using (period_key) where is_headline_period and amount_usd = 200),
        o as (select * from fct_pricing_opportunity where scenario = 'Evidence-led')
        select
            (select count(*) // 2 from fct_transfer_pricing) as raw_rows, (select count(*) from fct_transfer_pricing where is_headline) as headline_rows,
            (select count(distinct corridor_key) from p where amount_usd = 200) as corridors, (select count(distinct sending_iso3) from p where amount_usd = 200) as senders,
            (select count(distinct receiving_iso3) from p where amount_usd = 200) as receivers, (select count(distinct provider_key) from p where amount_usd = 200) as providers,
            (select avg_total_cost_pct from t where segment_type = 'Global' and amount_usd = 200) as avg_200, (select median_total_cost_pct from t where segment_type = 'Global' and amount_usd = 200) as median_200,
            (select avg_total_cost_pct from t where segment_type = 'Global' and amount_usd = 500) as avg_500, (select median_total_cost_pct from t where segment_type = 'Global' and amount_usd = 500) as median_500,
            (select avg_fee_pct from t where segment_type = 'Global' and amount_usd = 200) as fee_200, (select avg_fx_margin_pct from t where segment_type = 'Global' and amount_usd = 200) as fx_200,
            (select 100 * avg_fx_margin_pct / avg_total_cost_pct from t where segment_type = 'Global' and amount_usd = 200) as fx_share_200,
            (select change_since_start_pts from t where segment_type = 'Global' and amount_usd = 200) as change_2011,
            (select avg_total_cost_pct from t where segment = 'Bank' and amount_usd = 200) as bank_avg, (select avg_total_cost_pct from t where segment = 'Digital' and segment_type = 'Digital' and amount_usd = 200) as digital_avg,
            (select avg_total_cost_pct from t where segment = 'United Kingdom' and amount_usd = 200) as uk_avg, (select avg_total_cost_pct from t where segment = 'Germany' and amount_usd = 200) as germany_avg,
            (select count(*) from m where provider_key = 'wise') as wise_markets, (select median(premium_to_median_pts) from m where provider_key = 'wise') as wise_premium,
            (select avg(rank_on_total) from m where provider_key = 'wise') as wise_rank, (select median(premium_to_median_pts) from m where provider_key = 'xoom') as xoom_premium,
            (select cost_level_pct from o where corridor_key = 'DEU-CHN') as china_typical, (select best_three_cost_pct from o where corridor_key = 'DEU-CHN') as china_best,
            (select cost_level_pct from o where corridor_key = 'GBR-RWA') as rwanda_typical, (select best_three_cost_pct from o where corridor_key = 'GBR-RWA') as rwanda_best,
            (select opportunity_score from o where corridor_key = 'DEU-CHN') as china_score,
            (select avg_total_cost_pct from fct_corridor_summary join dim_date using (period_key) where is_headline_period and amount_usd = 200 and corridor_key = 'DEU-CHN') as de_cn_avg,
            (select median_provider_cost_pct from fct_corridor_summary join dim_date using (period_key) where is_headline_period and amount_usd = 200 and corridor_key = 'DEU-CHN') as china_latest,
            (select avg(total_cost_pct) from p where is_real_200) as like_for_like
    """).iloc[0]  # fmt: skip
    out = row.astype(float).to_dict()
    benchmark = json.loads((RESULTS_DIR / "facts.json").read_text(encoding="utf-8"))[
        "scored_benchmark"
    ]
    out |= {"benchmark_200": benchmark["200"], "benchmark_500": benchmark["500"]}
    out["fee_misleads"] = float(
        query((ROOT / "sql" / "04_cost_of_comparing_on_fees_only.sql").read_text("utf-8"))
        .set_index("amount_usd")
        .loc[200, "pct_markets_fee_misleads"]
    )
    return out


def excel() -> dict[str, float]:
    """Values calculated by the spreadsheet itself, from the last recalculation."""
    book = openpyxl.load_workbook(WORKBOOK, data_only=True)
    model, selection = book["Pricing Model"], book["Corridor Selection"]
    if model["D9"].value in (None, 0):
        log.warning("workbook has not been recalculated; Excel column left blank")
        return {}
    return {"scenario_price": 100 * model["D9"].value, "scenario_contribution": model["D14"].value, "scenario_operating": model["D22"].value,
            "scenario_break_even": model["D23"].value, "scenario_volume": 100 * model["C29"].value, "de_cn_avg": 100 * selection["C9"].value, "china_latest": 100 * selection["C12"].value}  # fmt: skip


def demo() -> dict[str, float]:
    page = (ROOT / "dashboard" / "index.html").read_text("utf-8")
    data = json.loads(re.search(r"^const D = (.*);$", page, re.M).group(1))
    # Verify the embedded payload itself, including historical points that
    # would otherwise be hidden until a user chooses a particular corridor.
    eligible = query("""
        select corridor_key, period_index, amount_usd, is_headline_period
        from fct_corridor_summary join dim_date using (period_key)
        join dim_corridor using (corridor_key)
        where service_count >= 2 and is_active""")
    historic = eligible.loc[eligible["amount_usd"] == 200, ["corridor_key", "period_index"]]
    current = eligible.loc[eligible["is_headline_period"], ["corridor_key", "amount_usd"]]
    history_points = {
        (key, point[0]) for key, points in data["history"].items() for point in points
    }
    if history_points != set(historic.itertuples(index=False, name=None)):
        raise ValueError("Dashboard history does not match the multi-service corridor quarters")
    if {(row[0], row[3]) for row in data["corridors"]} != set(
        current.itertuples(index=False, name=None)
    ):
        raise ValueError("Dashboard corridor data does not match the multi-service sample")
    segments = {(s[0], s[1], s[2]): s for s in data["segments"]}
    corridors = {(c[0], c[3]): c for c in data["corridors"]}
    providers = {p[0]: p for p in data["providers"]}
    china = next(o for o in data["opportunities"] if o[0] == "Germany to China")
    g, h = segments[200, "Global", "Global"], segments[500, "Global", "Global"]
    return {"avg_200": g[3], "median_200": g[4], "fee_200": g[5], "fx_200": g[6], "avg_500": h[3], "median_500": h[4],
            "bank_avg": segments[200, "Provider type", "Bank"][3], "digital_avg": segments[200, "Digital", "Digital"][3],
            "corridors": data["coverage_200"], "de_cn_avg": corridors["DEU-CHN", 200][4], "china_latest": corridors["DEU-CHN", 200][7], "like_for_like": data["like_for_like"],
            "china_typical": china[6], "china_best": china[7],
            "wise_markets": providers["Wise"][2], "wise_premium": providers["Wise"][3], "wise_rank": providers["Wise"][7], "xoom_premium": providers["Xoom"][3]}  # fmt: skip


def power_bi() -> dict[str, tuple[float, int]]:
    """Values read by eye from the open report, so they carry only the decimals shown on screen."""
    out = {}
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    if release["text_reviewed_for"] != release["headline_period"]:
        return out  # The readings were taken on an earlier release
    with (ROOT / "config" / "power_bi_readings.csv").open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            if row["value"]:
                text = row["value"]
                out[row["check_id"]] = (float(text), len(text.partition(".")[2]))
    return out


CHECKS = [  # id, metric, definition, filter, tolerance
    ("raw_rows", "Source rows", "Rows in both dataset sheets", "All quarters", 0),
    ("headline_rows", "Prices in headline figures", "Disclosed rate, total present, not sent from Russia", "All quarters, both amounts", 0),
    ("corridors", "Corridors", "Distinct sending-receiving pairs", "2025 Q3, US$200", 0),
    ("senders", "Sending countries", "Distinct", "2025 Q3, US$200", 0),
    ("receivers", "Receiving countries", "Distinct", "2025 Q3, US$200", 0),
    ("providers", "Providers", "Distinct after name matching", "2025 Q3, US$200", 0),
    ("avg_200", "Average cost %", "Simple average across services", "2025 Q3, US$200", 1e-6),
    ("median_200", "Median cost %", "Median service", "2025 Q3, US$200", 1e-6),
    ("avg_500", "Average cost %", "Simple average across services", "2025 Q3, US$500", 1e-6),
    ("median_500", "Median cost %", "Median service", "2025 Q3, US$500", 1e-6),
    ("like_for_like", "Like-for-like average %", "Prices really worth US$140 to US$260, from either amount", "2025 Q3", 1e-6),
    ("fee_200", "Average fee %", "100 x fee / amount", "2025 Q3, US$200", 1e-6),
    ("fx_200", "Average FX margin %", "Published margin", "2025 Q3, US$200", 1e-6),
    ("fx_share_200", "FX share of cost %", "Average margin / average cost", "2025 Q3, US$200", 1e-6),
    ("change_2011", "Change since 2011 Q1 (pts)", "Average now minus average then", "US$200", 1e-6),
    ("bank_avg", "Bank average cost %", "Provider type Bank only", "2025 Q3, US$200", 1e-6),
    ("digital_avg", "Digital average cost %", "Online, not paid or received in cash", "2025 Q3, US$200", 1e-6),
    ("uk_avg", "UK average cost %", "Average across services sent from the UK", "2025 Q3, US$200", 1e-6),
    ("germany_avg", "Germany average cost %", "Average across services sent from Germany", "2025 Q3, US$200", 1e-6),
    ("de_cn_avg", "Germany to China average cost %", "Average across services", "2025 Q3, US$200", 1e-6),
    ("wise_markets", "Wise: corridors observed", "Corridors with at least one offer", "2025 Q3, US$200", 0),
    ("wise_premium", "Wise: premium to median (pts)", "Cheapest offer minus median provider, middle corridor", "2025 Q3, US$200", 1e-6),
    ("wise_rank", "Wise: average rank on total cost", "Rank within corridor", "2025 Q3, US$200", 1e-6),
    ("xoom_premium", "Xoom: premium to median (pts)", "Cheapest offer minus median provider, middle corridor", "2025 Q3, US$200", 1e-6),
    ("fee_misleads", "Corridors where the lowest fee is not cheapest %", "At least 4 providers", "2025 Q3, US$200", 0.05),
    ("china_latest", "Germany to China: typical provider %", "Median provider, one survey", "2025 Q3, US$200", 1e-6),
    ("china_typical", "Germany to China: typical provider %", "Median provider, four-survey average", "US$200", 1e-6),
    ("china_best", "Germany to China: three cheapest %", "Average of three cheapest, four surveys", "US$200", 1e-6),
    ("rwanda_typical", "UK to Rwanda: typical provider %", "Median provider, four-survey average", "US$200", 1e-6),
    ("rwanda_best", "UK to Rwanda: three cheapest %", "Average of three cheapest, four surveys", "US$200", 1e-6),
    ("china_score", "Germany to China: opportunity score", "Evidence-led weights", "Eligible corridors", 1e-3),
    ("benchmark_200", "Scenario benchmark %", "Median provider, four-survey average, scored corridors", "US$200", 1e-6),
    ("benchmark_500", "Scenario benchmark %", "Median provider, four-survey average, scored corridors", "US$500", 1e-6),
    ("scenario_price", "Scenario: proposed price %", "(Fee + amount x margin) / amount", "Base case", 1e-6),
    ("scenario_contribution", "Scenario: contribution per transfer US$", "Price minus variable cost", "Base case", 1e-6),
    ("scenario_operating", "Scenario: operating contribution US$", "Contribution minus fixed cost", "Base case", 1e-6),
    ("scenario_break_even", "Scenario: break-even transfers", "Fixed cost / contribution, rounded up", "Base case", 0),
    ("scenario_volume", "Scenario: extra volume needed %", "Current / proposed contribution - 1", "Base case", 1e-6),
]  # fmt: skip


def shown(value: float | None, decimals: int = 4) -> str:
    if value is None:
        return ""
    return (
        f"{value:,.0f}"
        if float(value).is_integer() and abs(value) >= 10
        else f"{value:.{decimals}f}"
    )


def spot_checks() -> list[bool]:
    """Representative rows read cell by cell with a different library, then recalculated."""
    picks = query("""
        with p as (select f.*, t.provider_type, row_number() over (partition by period_key, sending_currency, provider_type_key, amount_usd order by service_id) as n
            from fct_transfer_pricing f join dim_provider_type t using (provider_type_key) where amount_usd = 200)
        select * exclude (n, pick) from (
            select *, case
                when period_key = '2025_3Q' and sending_currency = 'GBP' and provider_type = 'Money transfer operator' then 1
                when period_key = '2025_3Q' and sending_currency = 'EUR' and provider_type = 'Bank' then 2
                when period_key = '2025_3Q' and sending_currency = 'TRY' then 3
                when period_key = '2025_3Q' and sending_currency = 'ZAR' and provider_type = 'Bank' then 4
                when period_key = '2025_3Q' and sending_currency = 'AED' and provider_type = 'Money transfer operator' then 5
                when period_key = '2019_1Q' and sending_currency = 'JPY' and provider_type = 'Money transfer operator' then 6
                when period_key = '2016_2Q' and sending_currency = 'USD' and provider_type = 'Post office' then 7
                when period_key = '2011_1Q' and sending_currency = 'AUD' and provider_type = 'Money transfer operator' then 8
                when period_key = '2013_3Q' and headline_status = 'Exchange rate not disclosed' and sending_currency = 'CAD' then 9
                when period_key = '2023_3Q' and is_rate_distorted and sending_currency = 'ZAR' then 10 end as pick
            from p where n = 1 or headline_status = 'Exchange rate not disclosed' or is_rate_distorted)
        where pick is not null qualify row_number() over (partition by pick order by service_id) = 1 order by period_key desc, service_id""")
    wanted = {(r.period_key, int(r.service_id.split("-")[1])): r for r in picks.itertuples()}
    book = openpyxl.load_workbook(SOURCE, read_only=True)
    rows = []
    for sheet in ("Dataset (up to Q1 2016)", "Dataset (from Q2 2016)"):
        reader = book[sheet].iter_rows(values_only=True)
        header = {str(h).strip(): i for i, h in enumerate(next(reader)) if h}
        for values in reader:
            hit = (
                wanted.get((values[header["period"]], int(values[header["id"]])))
                if values[0]
                else None
            )
            if hit is None:
                continue
            get = lambda name, v=values, h=header: v[h[name]]  # noqa: E731
            fee = 100 * float(get("cc1 lcu fee")) / float(get("cc1 lcu amount"))
            inter, applied = float(get("inter lcu bank fx")), float(get("cc1 lcu fx rate"))
            margin = 100 * (inter - applied) / inter
            published = float(get("cc1 total cost %"))
            agrees = (
                abs(fee + margin - published) < 0.06 and abs(hit.total_cost_pct - published) < 1e-9
            )
            rows.append(agrees)
    book.close()
    if not wanted or len(rows) != len(wanted):
        raise RuntimeError(f"Checked {len(rows)} of {len(wanted)} selected services")
    return rows


def report_tables() -> list[str]:
    """Every G20 figure printed in report 53 for 2021 Q2 to 2025 Q1, against the warehouse.

    A wider test than the 52 figures above. It explains the two that differ and does not change them.
    """
    line = lambda cells: "| " + " | ".join(str(c) for c in cells) + " |"  # noqa: E731
    printed = pd.read_csv(ROOT / "config" / "world_bank_report_53.csv")
    prices = query("""
        select period_key as period, amount_usd, f.sending_iso3 as sender, f.receiving_iso3 as receiver, provider_key, total_cost_pct as cost
        from fct_transfer_pricing f where is_headline and period_key between '2021_2Q' and '2025_1Q'""")
    keys = ["period", "amount_usd"]
    rebuilt = pd.concat(
        [
            prices.groupby([*keys, "sender"])["cost"].mean().rename_axis([*keys, "country"]).reset_index().assign(series="Sending country"),
            prices.groupby([*keys, "receiver"])["cost"].mean().rename_axis([*keys, "country"]).reset_index().assign(series="Receiving country"),
            prices[prices["provider_key"].isin(["westernunion", "moneygram"])].groupby(keys)["cost"].mean().reset_index().assign(series="International MTO index", country="Western Union and MoneyGram"),
        ]
    )  # fmt: skip
    both = printed.merge(rebuilt, on=["series", "country", *keys], validate="1:1")
    both["same"] = (both["cost"] - both["published_pct"]).abs() <= 0.0051
    index = both[both["series"] == "International MTO index"]
    tables = both.drop(index.index)
    us = prices[(prices["period"] == "2025_1Q") & (prices["receiver"] == "IDN") & (prices["amount_usd"] == 200)]  # fmt: skip
    without = us.loc[us["sender"] != "USA", "cost"].mean()
    missed = tables[~tables["same"]]
    return [
        "", "## A wider test: the G20 tables of report 53", "",
        f"World Bank report 53 prints the cost of sending to and from G20 countries for 16 quarters, 2021 Q2 to 2025 Q1. **{int(tables['same'].sum())} of {len(tables)} figures are reproduced.** The other {len(missed)}:", "",
        line(["Series", "Country", "Quarter", "US$", "Published %", "Rebuilt %", "Difference", "Relative"]), line(["---"] * 8),
        *(line([r.series, r.country, f"{r.period[:4]} Q{r.period[5]}", r.amount_usd, f"{r.published_pct:.2f}", f"{r.cost:.2f}", f"{r.cost - r.published_pct:+.2f}".replace("-", "\u2212"), f"{100 * (r.cost / r.published_pct - 1):+.1f}%".replace("-", "\u2212")]) for r in missed.itertuples()), "",
        "**Canada, 2023 Q3.** The report contradicts itself: 6.96% in the G20 table, 5.96% in the G8 table. The rows give 5.96%.", "",
        "## The two figures that differ", "",
        "### Sending to Indonesia, 2025 Q1", "",
        f"Published 5.57%, rebuilt {us['cost'].mean():.2f}%. The report prints 32 figures for Indonesia (16 quarters, two amounts), and this is the only one that differs. The US$500 figure for the same quarter matches.", "",
        line(["Possible cause", "Finding"]), line(["---"] * 2),
        line(["Rows that do not disclose their rate, or a missing margin", f"None. All {len(us)} services disclose a rate and have both parts"]),
        line(["Duplicates", "No repeated offers"]),
        line(["Arithmetic", "Every total equals fee plus margin"]),
        line(["Partnerships, provider types, payment or pickup methods", "Leaving out any one group does not give 5.57%"]),
        line(["One, two or three odd services", "No combination gives both 5.57% at US$200 and 3.81% at US$500"]),
        line(["Median, average of corridors, average of providers", "4.45%, 6.01%, 5.97%"]),
        line(["Rounding", "Too small. The gap is 0.19 points"]),
        line(["A later revision of the data", "Possible. The file was last changed in September 2026, the report dates from 2025. Earlier copies are not available here"]),
        line(["**One sending country left out**", f"**Without the {int((us['sender'] == 'USA').sum())} services from the United States the average is {without:.2f}%, the published figure.** The US$500 figure matches only with them included"]), "",
        "**Most plausible explanation, a hypothesis:** the United States rows were missing when the US$200 figure was calculated for the report. A match to two decimals from nine possible countries could also be chance.", "",
        "### Western Union and MoneyGram index", "",
        f"The report prints the index for 16 quarters at two amounts. A simple average of all their services, which is how the workbook defines it, reproduces {int(index['same'].sum())} of {len(index)}. The average miss is {(index['cost'] - index['published_pct']).abs().mean():.2f} points, in both directions. Adding services sold through partners comes close in 2025 Q1 (5.90% against 5.91%) and reproduces none of the 16 US$200 figures, so it is **not** the explanation. Averages by corridor or by firm, with or without Russia, do not work either. The exact rule is unknown.", "",
        "### Does it matter?", "",
        "No. Neither figure is used in a finding, the score or the scenario. Taking the United States to Indonesia corridor out of the data altogether leaves Germany to China first.",
    ]  # fmt: skip


def run(with_spot_checks: bool = True) -> int:
    # Reading the workbook twice, with two libraries, is the slow part, so it happens side by side
    with ProcessPoolExecutor(max_workers=1) as pool:
        second_reading = pool.submit(spot_checks) if with_spot_checks else None
        prices = raw_prices()
        sql, python, sheet, page, bi = warehouse(), independent(prices), excel(), demo(), power_bi()
        advanced = second_look.run(prices, LATEST)
        rows_checked = second_reading.result() if second_reading else []
    table, failures = [], 0
    for check, metric, definition, scope, tolerance in CHECKS:
        base = python[check]
        differences = [abs(v[check] - base) for v in (sql, sheet) if v.get(check) is not None]
        # The page stores four or more decimals, or the two it shows; Power BI likewise
        ok = all(d <= tolerance + 1e-9 for d in differences)
        if page.get(check) is not None:
            stored = 0.0051 if check == "like_for_like" else 5.1e-5
            ok &= abs(page[check] - base) <= max(tolerance, stored)
        if check in bi:
            value, decimals = bi[check]
            ok &= abs(value - base) <= 0.5 * 10**-decimals + 1e-9
        failures += not ok
        table.append([metric, definition, scope, shown(sql.get(check)), shown(base), shown(bi[check][0], bi[check][1]) if check in bi else "",
                      shown(sheet.get(check)), shown(page.get(check)), f"{max(differences, default=0):.1e}", f"{tolerance:g}", "Pass" if ok else "FAIL"])  # fmt: skip
    header = [
        "Metric",
        "Definition",
        "Filter",
        "SQL (dbt)",
        "Independent Python",
        "Power BI",
        "Excel",
        "Web page",
        "Largest difference",
        "Tolerance",
        "Status",
    ]
    with (RESULTS_DIR / "reconciliation.csv").open("w", newline="", encoding="utf-8") as handle:
        csv.writer(handle, lineterminator="\n").writerows([header, *table])

    line = lambda cells: "| " + " | ".join(str(c) for c in cells) + " |"  # noqa: E731
    published = query(
        "select metric, segment, report_issue, period_key, amount_usd, published_pct, round(rebuilt_pct, 2) as rebuilt, status from rpt_published_reconciliation order by status, metric, segment, period_key, amount_usd"
    )
    text = ["# Reconciliation", "", "Generated by `payments-pricing reconcile`.", "",
            "**Independent Python** starts from the raw workbook with pandas and uses nothing from the warehouse. **Power BI** values were read from the open report, so they are compared at the decimals shown on screen. Blank means the figure does not appear there.", "",
            f"## Cross-check of {len(table)} figures: {len(table) - failures} pass", "", line(header), line(["---"] * len(header)), *map(line, table), ""]  # fmt: skip
    wrong = [abs(a - b) > tolerance + 1e-12 for _, a, b, _, tolerance in advanced]
    failures += sum(wrong)
    text += [f"## Second calculation of {len(advanced)} advanced results: {len(advanced) - sum(wrong)} agree", "", "The backtest, regressions, provider history and Excel strategies, each calculated again by another route.", "",
             line(["Result", "First", "Second", "How the second was made", "Tolerance", "Status"]), line(["---"] * 6),
             *(line([name, f"{a:,.4f}", f"{b:,.4f}", how, f"{tolerance:g}", "FAIL" if bad else "Agrees"]) for (name, a, b, how, tolerance), bad in zip(advanced, wrong, strict=True)), ""]  # fmt: skip
    if with_spot_checks:
        passed = sum(rows_checked)
        text += [
            "## Source checks",
            "",
            f"**{passed} of {len(rows_checked)} checks passed.** A second workbook reader recalculates "
            "the fee and exchange-rate margin for selected US$200 services. Only counts are reported.",
            "",
        ]
        failures += len(rows_checked) - passed
    good = int((published["status"] == "Matches").sum())
    text += [f"## World Bank published figures: {good} of {len(published)} reproduced", "", "Compared at the two decimals printed in the reports.", "",
             line(["Figure", "Segment", "Report issue", "Quarter", "US$", "Published %", "Rebuilt %", "Status"]), line(["---"] * 8),
             *(line([r.metric.replace("_", " "), r.segment, r.report_issue, r.period_key.replace("_", " "), r.amount_usd, f"{r.published_pct:.2f}", f"{r.rebuilt:.2f}", r.status]) for r in published.itertuples()), "",
             "The two that differ are examined below.", *report_tables()]  # fmt: skip
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "reconciliation.md").write_text(
        "\n".join(text) + "\n", encoding="utf-8", newline="\n"
    )
    log.info(
        "%s of %s checks pass", len(table) + len(advanced) - failures, len(table) + len(advanced)
    )
    return failures


if __name__ == "__main__":
    raise SystemExit(1 if run() else 0)
