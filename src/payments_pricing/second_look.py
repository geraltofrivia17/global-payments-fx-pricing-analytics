"""Second calculations for the analyses that go beyond averages. Used by `payments-pricing reconcile`.

Each result is calculated again by a different route: another language, another library or the raw
workbook. Returns rows of (result, first value, second value, how the second was made, tolerance).
"""

from __future__ import annotations

import csv
import json

import numpy as np
import openpyxl
import pandas as pd
import statsmodels.api as sm
from scipy import sparse
from scipy.stats import t as student

from .config import RELEASE, RESULTS_DIR, ROOT
from .provider_history import STEP
from .regression import FEATURES, services
from .scenarios import Scenario, elasticity_needed, respond, volume_to_offset
from .stats import query, within

WORKBOOK = ROOT / "excel" / "Payments_Pricing_Scenario_Model.xlsx"


def saved(name: str) -> dict:
    return json.loads((RESULTS_DIR / f"{name}.json").read_text(encoding="utf-8"))


def text_is_current() -> bool:
    """Readings by eye belong to the release whose text was reviewed."""
    release = json.loads(RELEASE.read_text(encoding="utf-8"))
    return release["text_reviewed_for"] == release["headline_period"]


def backtest() -> list[tuple]:
    """The whole backtest again as one SQL query."""
    sql = query((ROOT / "sql" / "11_backtest_of_the_opportunity_score.sql").read_text("utf-8")).set_index("starting_year")  # fmt: skip
    first = saved("backtest")
    every = {r["rule"]: 100 * r["hit_rate"] for r in first["results"]["all"]}
    yearly = max(
        abs(100 * o[mine] - sql.loc[o["origin"][:4], theirs])
        for o in first["starting_points"]
        for mine, theirs in (("rival", "cost_alone_pct"), ("headline", "evidence_led_pct"), ("chance", "chance_pct"))
    )  # fmt: skip
    how = "One SQL query (sql/11)"
    return [
        ("Backtest: evidence-led hit rate %", every["Evidence-led"], float(sql.loc["All", "evidence_led_pct"]), how, 0.05),
        ("Backtest: cost-alone hit rate %", every["Cost alone"], float(sql.loc["All", "cost_alone_pct"]), how, 0.05),
        ("Backtest: customer affordability hit rate %", every["Customer affordability"], float(sql.loc["All", "affordability_pct"]), how, 0.05),
        ("Backtest: largest difference in any year", 0.0, float(yearly), how, 0.051),
    ]  # fmt: skip


def backtest_interval() -> list[tuple]:
    """The interval behind "not statistically clear", from a formula instead of resampling."""
    close = next(r for r in saved("backtest")["against_cost_alone"] if r["rule"] == "Customer affordability")  # fmt: skip
    picks = pd.read_csv(RESULTS_DIR / "backtest_picks.csv").dropna(subset=["opening"])
    parts = []
    for rule in ("Customer affordability", "Cost alone"):
        chosen = picks[f"picked by {rule}"].astype(float)
        rate = (chosen * picks["opening"]).sum() / chosen.sum()
        parts.append((rate, chosen * (picks["opening"] - rate) / chosen.sum()))
    by_corridor = (parts[0][1] - parts[1][1]).groupby(picks["corridor_key"]).sum()
    by_corridor = by_corridor[by_corridor.ne(0)]
    n = len(by_corridor)
    reach = student.ppf(0.975, n - 1) * np.sqrt((by_corridor**2).sum() * n / (n - 1))
    gap = parts[0][0] - parts[1][0]
    off = max(abs(100 * (gap - reach) - 100 * close["ci95"][0]), abs(100 * (gap + reach) - 100 * close["ci95"][1]))  # fmt: skip
    return [("Backtest: ends of the affordability interval, points apart", 0.0, float(off), "Cluster-robust formula", 0.5)]  # fmt: skip


def ranking_stability() -> list[tuple]:
    """Shares of random weightings, from new draws, another seed and ranks rebuilt from the marts."""
    short = pd.read_csv(RESULTS_DIR / "opportunity_shortlist.csv").set_index("corridor_key")
    d = query("select * from fct_pricing_opportunity where scenario = 'Evidence-led'").set_index("corridor_key")  # fmt: skip
    raw = d[["cost_level_pct", "persistence_share", "customer_gap_pts", "provider_count", "receiving_inflow_usd_million"]].astype(float).round(9)  # fmt: skip
    raw["provider_count"] *= -1
    scores = ((raw.rank(method="min") - 1) / (len(raw) - 1)).to_numpy()
    draws = np.random.default_rng(987).exponential(size=(50_000, 5))
    best = np.argpartition(-(draws / draws.sum(axis=1, keepdims=True)) @ scores.T, 19, axis=1)[:, :20]  # fmt: skip
    share = pd.Series(np.bincount(best.ravel(), minlength=len(raw)) / len(draws), index=raw.index)
    first = short["random_weight_top20_share"]
    off = float((share - first.reindex(share.index)).abs().max())
    return [
        ("Shortlist: largest gap in a share of weightings (points)", 0.0, 100 * off, "50,000 new draws", 2.0),
        ("Shortlist: corridors in the top 20 under most weightings", float((first > 0.5).sum()), float((share > 0.5).sum()), "50,000 new draws", 0),
    ]  # fmt: skip


def regressions() -> list[tuple]:
    first = saved("regression")
    d = services()
    d = d[d["amount_usd"] == 200].reset_index(drop=True)
    names = list(FEATURES)
    flat = within(d, ["total", *names], ["market"])
    groups = np.column_stack([pd.factorize(d[c])[0] for c in ("corridor_key", "provider_key")])
    one = sm.OLS(flat["total"], flat[names]).fit(cov_type="cluster", cov_kwds={"groups": groups[:, 0], "use_correction": False})  # fmt: skip
    g, n, k = len(set(groups[:, 0])), len(d), len(names)
    scale = np.sqrt(g / (g - 1) * (n - 1) / (n - k - d["market"].nunique()))
    bank = first["service_models"]["models"]["total"]["coefficients"]["bank"]

    # Same-service trend: all service and quarter effects estimated together with a sparse solver
    t = query("""
        select f.corridor_key || f.provider_key || f.provider_type_key || f.service_key as service, f.period_key, avg(total_cost_pct) as total
        from fct_transfer_pricing f join dim_date d using (period_key)
        where is_comparable and amount_usd = 200 and has_payment_detail group by all order by 1, 2""")
    unit, quarter = pd.factorize(t["service"])[0], pd.factorize(t["period_key"], sort=True)[0]
    rows = np.arange(len(t))
    ones = np.ones(len(t))
    keep = quarter > 0
    design = sparse.hstack([
        sparse.csr_matrix((ones, (rows, unit))),
        sparse.csr_matrix((ones[keep], (rows[keep], quarter[keep] - 1)), shape=(len(t), quarter.max())),
    ]).tocsr()  # fmt: skip
    solved = sparse.linalg.lsqr(design, t["total"].to_numpy(), atol=1e-12, btol=1e-12, iter_lim=20000)[0]  # fmt: skip
    trend = first["same_service_trend"]["total"]["same_service_change"]["estimate"]
    return [
        ("Regression: bank against operator (pts)", bank["estimate"], float(one.params["bank"]), "statsmodels OLS", 1e-6),
        ("Regression: its standard error, by corridor", bank["std_error"], float(one.bse["bank"] * scale), "statsmodels clustered covariance", 1e-6),
        ("Same services: change since 2016 Q2 (pts)", trend, float(solved[-1]), "Sparse least squares with every effect", 1e-4),
    ]  # fmt: skip


def providers(prices: pd.DataFrame) -> list[tuple]:
    """Staying power from the raw workbook; fee cuts with pandas in place of SQL windows."""
    first = saved("provider_history")
    base = prices[prices["disclosed"] & prices["s"].ne("RUS") & prices["total"].notna()]
    order = {p: i for i, p in enumerate(sorted(base["period"].unique()))}
    offers = base[base["period"] >= "2016_2Q"].groupby(["period", "corridor", "key"])["total"].min().reset_index()  # fmt: skip
    by = offers.groupby(["period", "corridor"])["total"]
    offers["top"] = by.rank(method="min") <= 3
    offers = offers[by.transform("size") >= 6].assign(i=lambda f: f["period"].map(order))
    pair = offers.merge(offers.assign(i=offers["i"] - 4), on=["i", "corridor", "key"], suffixes=("", "_later"))  # fmt: skip
    kept = 100 * pair.loc[pair["top"], "top_later"].mean()

    d = query("""
        select corridor_key, provider_key, provider_type_key, service_key, d.period_index, amount_lcu, fee_pct, fx_margin_pct
        from fct_transfer_pricing f join dim_date d using (period_key)
        where amount_usd = 200 and is_comparable and fx_status = 'Converted' and d.has_payment_detail""")
    keys = ["corridor_key", "provider_key", "provider_type_key", "service_key"]
    s = d.groupby([*keys, "period_index"]).agg(amount=("amount_lcu", "median"), fee=("fee_pct", "mean"), fx=("fx_margin_pct", "mean")).reset_index()  # fmt: skip
    last = s.groupby(keys)[["period_index", "amount", "fee", "fx"]].shift()
    valid = (s["period_index"] - last["period_index"] == 1) & (s["amount"] == last["amount"])
    cut = valid & (s["fee"] - last["fee"] <= -STEP)
    up = 100 * (s["fx"] - last["fx"] >= STEP)[cut].mean()
    return [
        ("Top-three places kept a year later %", first["staying_cheap"]["top_three_kept"], float(kept), "pandas from the raw workbook", 1e-6),
        ("Margin rises after a fee cut %", first["fee_cuts"]["margin_up_after_cut"]["share"], float(up), "pandas shift instead of SQL LAG", 0.05),
    ]  # fmt: skip


def affordability(prices: pd.DataFrame, latest: str) -> list[tuple]:
    now = prices[prices["disclosed"] & prices["s"].ne("RUS") & prices["period"].eq(latest)]
    above = int((now.groupby("corridor")["total"].mean() > 5).sum())
    return [("Corridors averaging above 5%", saved("affordability")["corridors_above_5pct"], above, "pandas from the raw workbook", 0)]  # fmt: skip


def pricing_sheet() -> list[tuple]:
    """Every result on the Pricing Strategies and Assumption Drivers sheets, against scenarios.py."""
    book = openpyxl.load_workbook(WORKBOOK, data_only=True)
    ws, inputs = book["Pricing Strategies"], book["Assumptions"]
    amount = book["Corridor Selection"]["C5"].value
    value = {inputs[f"B{r}"].value: inputs[f"G{r}"].value for r in range(7, 18)}
    if ws["C18"].value in (None, "") or not all(isinstance(v, (int, float)) for v in value.values()):  # fmt: skip
        return []

    def case(d_fee=0.0, d_fx=0.0, d_proc=0.0, d_fixed=0.0, d_cac=0.0, **more) -> Scenario:
        return Scenario(**({
            "amount": amount, "monthly_transfers": value["Monthly transfers at the current price"],
            "fee": value["Current fee per transfer"] + d_fee, "fx_margin_pct": 100 * (value["Current FX margin"] + d_fx),
            "processing_cost": value["Processing cost per transfer"] * (1 + d_proc), "variable_cost_pct": 100 * value["Variable cost"],
            "fixed_monthly_cost": value["Fixed monthly cost"] * (1 + d_fixed), "new_customers": value["New customers a month"],
            "acquisition_cost": value["Acquisition cost per new customer"] * (1 + d_cac),
        } | more))  # fmt: skip

    labels = {ws[f"B{r}"].value: r for r in range(1, 60)}
    top = labels["2. Result if volume does not change"] + 1
    grid = labels["Assumed elasticity"] + 1
    today, gaps, cells = case(), [], 0
    strategies = next(i for i in range(60) if not ws[f"B{6 + i}"].value)
    for i in range(strategies):
        new = case(*(ws.cell(6 + i, c).value for c in range(3, 8)))
        expected = {"C": new.customer_cost, "D": new.customer_cost_pct / 100, "E": today.customer_cost - new.customer_cost, "F": new.monthly_revenue,
                    "G": new.contribution_per_transfer, "H": new.operating_contribution, "I": np.ceil(new.break_even_transfers)}  # fmt: skip
        if (needed := elasticity_needed(today, new)) is not None:
            expected["K"] = needed
        if new.fixed_monthly_cost == today.fixed_monthly_cost:
            expected["J"] = volume_to_offset(today, new)
        for column, right in expected.items():
            gaps.append(abs(ws[f"{column}{top + i}"].value - right))
        for c in range(3, 9):
            elasticity = ws.cell(grid - 1, c).value
            gaps.append(abs(ws.cell(grid + i, c).value - respond(today, new, elasticity).operating_contribution))  # fmt: skip
    cells = len(gaps)

    ws = book["Assumption Drivers"]
    step, dollars = ws["C4"].value, ws["C5"].value
    proposed = {"fee": value["Proposed fee per transfer"], "fx_margin_pct": 100 * value["Proposed FX margin"],
                "monthly_transfers": value["Monthly transfers at the current price"] * (1 + value["Change in transfers after the price change"])}  # fmt: skip
    base = case(**proposed)
    fields = ["fee", "fx_margin_pct", "monthly_transfers", "fixed_monthly_cost", "processing_cost", "variable_cost_pct", "acquisition_cost"]  # fmt: skip
    for r, name in enumerate(fields, start=8):
        now = getattr(base, name)
        low, high = (max(0, now - dollars), now + dollars) if name == "acquisition_cost" else (now * (1 - step), now * (1 + step))  # fmt: skip
        for column, moved in (("D", low), ("E", high)):
            right = case(**(proposed | {name: moved})).operating_contribution
            gaps.append(abs(ws[f"{column}{r}"].value - right))
    return [(f"Excel strategies and drivers: largest gap in {len(gaps)} cells ({cells} + {len(gaps) - cells})", 0.0, float(max(gaps)), "Python scenarios.py", 1e-6)]  # fmt: skip


def evidence_page() -> list[tuple]:
    """What the Power BI Evidence page shows, against the result files it should agree with."""
    with (ROOT / "config" / "power_bi_readings.csv").open(encoding="utf-8") as handle:
        read = {r["check_id"]: r["value"] for r in csv.DictReader(handle)}
    rates = {r["rule"]: 100 * r["hit_rate"] for r in saved("backtest")["results"]["all"]}
    moves = {r["provider"]: r for r in saved("provider_history")["matched_change"]}
    expected = {
        "led_open": rates["Evidence-led"], "cost_open": rates["Cost alone"], "affordability_open": rates["Customer affordability"], "chance_open": rates["Chance"],
        "wise_2017": moves["Wise"]["gap_before"], "wise_now": moves["Wise"]["gap_now"],
        "moneygram_now": moves["MoneyGram"]["gap_now"], "western_2017": moves["Western Union"]["gap_before"],
        "western_matched": moves["Western Union"]["matched"],
    }  # fmt: skip
    # Half of the last decimal shown is the most that rounding can explain
    wrong = [
        name for name, value in expected.items()
        if abs(float(read[f"evidence_{name}"]) - value) > 0.5 * 10 ** -len(read[f"evidence_{name}"].partition(".")[2]) + 1e-9
    ]  # fmt: skip
    return [(f"Power BI Evidence page: values that differ, of {len(expected)}", 0.0, float(len(wrong)), "Read from the open report", 0)]  # fmt: skip


def run(prices: pd.DataFrame, latest: str) -> list[tuple]:
    return [
        *backtest(), *backtest_interval(), *ranking_stability(), *regressions(), *providers(prices), *affordability(prices, latest), *pricing_sheet(),
        *(evidence_page() if text_is_current() else []),
    ]  # fmt: skip
