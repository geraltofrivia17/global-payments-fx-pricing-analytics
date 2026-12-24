"""Sensitivity of the corridor shortlist. Writes reports/results/opportunity_*.csv and .json.

The scores come from dbt. Here they are recomputed independently from corridor summaries, then
stressed: 5,000 random weightings, a different normalisation, and leaving out one factor at a time.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from .config import RESULTS_DIR, SEED, get_logger
from .stats import query

log = get_logger("opportunity")
FACTORS = ["cost_level", "persistence", "customer_gap", "low_competition", "market_size"]
RAW = {
    "cost_level": ("cost_level_pct", 1),
    "persistence": ("persistence_share", 1),
    "customer_gap": ("customer_gap_pts", 1),
    "low_competition": ("provider_count", -1),
    "market_size": ("receiving_inflow_usd_million", 1),
}
DRAWS = 5000
TOP = 20


def percentile(values: pd.Series) -> np.ndarray:
    """Same definition as SQL percent_rank: ties share the lowest rank."""
    return 100 * (rankdata(values, method="min") - 1) / (len(values) - 1)


def load() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    factors = query("""
        select o.*, c.corridor_name, c.focus_market, c.sending_country, c.receiving_country,
            c.receiving_region from intermediate.int_opportunity_factors o
        join dim_corridor c using (corridor_key)""")
    weights = query("select * from seeds.scoring_weights").pivot(
        index="scenario", columns="component", values="weight"
    )[FACTORS]
    ranks = query(
        "select corridor_key, scenario, opportunity_score, scenario_rank from fct_pricing_opportunity"
    )
    return factors, weights, ranks


def run() -> dict:
    factors, weights, sql_scores = load()
    eligible = (
        factors[factors["eligibility"] == "Eligible"]
        .sort_values("corridor_key")
        .reset_index(drop=True)
    )
    signed = pd.DataFrame({k: eligible[c] * sign for k, (c, sign) in RAW.items()})
    scores = np.column_stack([percentile(signed[f]) for f in FACTORS])

    own = pd.DataFrame(
        scores @ weights.to_numpy().T, columns=weights.index, index=eligible["corridor_key"]
    )
    check = (
        own.stack()
        .rename("python")
        .reset_index()
        .merge(sql_scores, on=["corridor_key", "scenario"])
    )
    largest_gap = float((check["python"] - check["opportunity_score"]).abs().max())

    rng = np.random.default_rng(SEED)
    draws = rng.dirichlet(np.ones(len(FACTORS)), size=DRAWS)
    order = (-(scores @ draws.T)).argsort(axis=0)
    in_top = np.zeros(len(eligible))
    np.add.at(in_top, order[:TOP].ravel(), 1)
    eligible["random_weight_top20_share"] = in_top / DRAWS

    ranks = sql_scores.pivot(index="corridor_key", columns="scenario", values="scenario_rank")
    eligible = eligible.merge(ranks, on="corridor_key")
    scenarios = list(weights.index)
    eligible["scenarios_in_top20"] = (eligible[scenarios] <= TOP).sum(axis=1)
    eligible["average_rank"] = eligible[scenarios].mean(axis=1)

    equal = np.full(len(FACTORS), 1 / len(FACTORS))
    base = set(np.argsort(-(scores @ equal))[:TOP])
    log_size = signed.assign(market_size=np.log(signed["market_size"]))
    minmax = ((log_size - log_size.min()) / (log_size.max() - log_size.min())).to_numpy()
    overlap = {
        "min-max scaling, log market size": len(base & set(np.argsort(-(minmax @ equal))[:TOP]))
    }
    for i, name in enumerate(FACTORS):
        keep = np.array([0.0 if j == i else 0.25 for j in range(len(FACTORS))])
        overlap[f"without {name}"] = len(base & set(np.argsort(-(scores @ keep))[:TOP]))

    def verdict(row) -> str:
        if row["scenarios_in_top20"] >= 3 and row["random_weight_top20_share"] >= 0.5:
            return "Consistently high"
        if row["scenarios_in_top20"] >= 1:
            return "Depends on strategy"
        return "Not a priority"

    eligible["verdict"] = eligible.apply(verdict, axis=1)
    # A corridor that is expensive now but was cheap for most of three years needs its prices re-checked
    eligible["recent_price_jump"] = eligible["persistence_share"] < 0.5
    eligible["needs_compliance_review"] = (eligible["fatf_status"] != "Not listed") | eligible[
        "has_uk_sanctions_regime"
    ]
    # A wide gap to the cheapest three can mean cheap options already exist. Only where
    # even the cheapest three are expensive is there clear room for a new provider to undercut.
    threshold = eligible["best_three_cost_pct"].quantile(0.75)
    eligible["route"] = np.where(
        eligible["best_three_cost_pct"] >= threshold,
        "Room to undercut",
        "Cheap options already exist",
    )
    # The backtest found that ranking on cost alone predicts lasting openings better than the score
    eligible["rank_on_cost_alone"] = (
        eligible["cost_level_pct"].rank(method="min", ascending=False).astype(int)
    )
    eligible = eligible.sort_values(
        ["random_weight_top20_share", "average_rank"], ascending=[False, True]
    )

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    columns = [
        "corridor_key", "corridor_name", "focus_market", "receiving_region", "verdict", *scenarios,
        "scenarios_in_top20", "random_weight_top20_share", "average_rank", "cost_level_pct",
        "best_three_cost_pct", "customer_gap_pts", "provider_count", "persistence_share", "fx_margin_pct",
        "receiving_inflow_usd_million", "service_observations", "fatf_status", "has_uk_sanctions_regime",
        "needs_compliance_review", "recent_price_jump", "route", "rank_on_cost_alone",
    ]  # fmt: skip
    # Stabilise half-way decimals before formatting four-place CSV values.
    eligible[columns].round(9).to_csv(
        RESULTS_DIR / "opportunity_shortlist.csv", index=False, float_format="%.4f"
    )
    screened = factors[factors["eligibility"] != "Eligible"]
    screened[["corridor_key", "corridor_name", "eligibility", "recent_quarters", "provider_count", "cost_level_pct", "amount_real_usd"]].sort_values(
        ["eligibility", "corridor_key"]
    ).to_csv(RESULTS_DIR / "opportunity_screened_out.csv", index=False, float_format="%.4f")  # fmt: skip
    result = {
        "eligible_corridors": len(eligible),
        "screened_out": screened["eligibility"].value_counts().to_dict(),
        "verdicts": eligible["verdict"].value_counts().to_dict(),
        "largest_sql_python_score_gap": largest_gap,
        "factor_rank_correlation": pd.DataFrame(scores, columns=FACTORS).corr().round(3).to_dict(),
        "equal_weight_top20_overlap": overlap,
        "random_weightings": DRAWS,
        "undercut_threshold_pct": float(threshold),
    }
    (RESULTS_DIR / "opportunity_sensitivity.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8"
    )
    log.info("wrote opportunity_shortlist.csv (%s corridors)", len(eligible))
    return result


if __name__ == "__main__":
    run()
