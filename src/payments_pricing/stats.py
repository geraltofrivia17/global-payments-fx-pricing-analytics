"""Statistical analysis. Reads the warehouse, writes reports/results/statistics.json.

Prices inside one corridor move together, so a corridor (not a price) is the unit of evidence:
bootstraps resample whole corridors and regressions cluster their standard errors by corridor.
The survey is not a random sample of transfers, so intervals describe how much results depend
on which corridors were surveyed, not uncertainty about what customers actually paid.
"""

from __future__ import annotations

import json

import duckdb
import numpy as np
import pandas as pd
from scipy import stats as st
from statsmodels.stats.multitest import multipletests

from .config import HEADLINE_PERIOD, RESULTS_DIR, SEED, WAREHOUSE, get_logger

log = get_logger("stats")
DRAWS = 5000


def query(sql: str, warehouse=WAREHOUSE) -> pd.DataFrame:
    with duckdb.connect(str(warehouse), read_only=True) as con:
        con.execute("set search_path = 'marts'")
        return con.execute(sql).df()


def interval(draws: np.ndarray) -> list[float]:
    return [float(v) for v in np.percentile(draws, [2.5, 97.5])]


def cluster_bootstrap_mean(frame: pd.DataFrame, value: str, cluster: str) -> list[float]:
    """95% interval for a mean, resampling whole clusters."""
    grouped = frame.groupby(cluster)[value].agg(["sum", "count"]).to_numpy()
    rng = np.random.default_rng(SEED)
    picks = rng.integers(0, len(grouped), size=(DRAWS, len(grouped)))
    totals = grouped[picks].sum(axis=1)
    return interval(totals[:, 0] / totals[:, 1])


def paired_summary(gaps: pd.Series) -> dict:
    """Gaps are one value per corridor, so each corridor counts once."""
    values = gaps.dropna().to_numpy()
    rng = np.random.default_rng(SEED)
    picks = rng.integers(0, len(values), size=(DRAWS, len(values)))
    return {
        "corridors": len(values),
        "mean_gap_pts": float(values.mean()),
        "mean_ci95": interval(values[picks].mean(axis=1)),
        "median_gap_pts": float(np.median(values)),
        "median_ci95": interval(np.median(values[picks], axis=1)),
        "share_of_corridors_positive": float((values > 0).mean()),
        "wilcoxon_p": float(st.wilcoxon(values).pvalue),
    }


def within(frame: pd.DataFrame, columns: list[str], groups: list[str]) -> pd.DataFrame:
    """Remove fixed effects by repeated demeaning (exact for one grouping)."""
    out = frame[columns].astype(float).copy()
    for _ in range(200 if len(groups) > 1 else 1):
        before = out.to_numpy().copy()
        for group in groups:
            out -= out.groupby(frame[group]).transform("mean")
        if np.abs(out.to_numpy() - before).max() < 1e-10:
            break
    return out


def clustered_ols(y, x: pd.DataFrame, cluster: pd.Series, absorbed: int) -> dict:
    """OLS on demeaned data with cluster-robust standard errors."""
    matrix, target = x.to_numpy(float), np.asarray(y, float)
    bread = np.linalg.inv(matrix.T @ matrix)
    beta = bread @ matrix.T @ target
    scores = (
        pd.DataFrame(matrix * (target - matrix @ beta)[:, None]).groupby(cluster.to_numpy()).sum()
    )
    g, n, k = len(scores), len(target), matrix.shape[1]
    scale = g / (g - 1) * (n - 1) / max(n - k - absorbed, 1)
    covariance = scale * bread @ (scores.T.to_numpy() @ scores.to_numpy()) @ bread
    error = np.sqrt(np.diag(covariance))
    critical = st.t.ppf(0.975, g - 1)
    return {
        "observations": n,
        "clusters": g,
        "coefficients": {
            name: {
                "estimate": float(b),
                "std_error": float(e),
                "ci95": [float(b - critical * e), float(b + critical * e)],
                "p_value": float(2 * st.t.sf(abs(b / e), g - 1)),
            }
            for name, b, e in zip(x.columns, beta, error, strict=True)
        },
    }


def distribution() -> dict:
    d = query("""
        select corridor_key, total_cost_pct from fct_transfer_pricing
        join dim_date using (period_key)
        where is_headline and is_headline_period and amount_usd = 200""")
    v = d["total_cost_pct"]
    top = v >= v.quantile(0.95)
    return {
        "services": len(v),
        "mean": float(v.mean()),
        "mean_ci95_cluster_bootstrap": cluster_bootstrap_mean(d, "total_cost_pct", "corridor_key"),
        "median": float(v.median()),
        "std_dev": float(v.std()),
        "skewness": float(st.skew(v)),
        "percentiles": {
            str(p): float(v.quantile(p / 100)) for p in (5, 10, 25, 50, 75, 90, 95, 99)
        },
        "mean_without_top_5pct": float(v[~top].mean()),
        "share_at_or_below_3pct": float((v <= 3).mean()),
        "share_above_10pct": float((v > 10).mean()),
        "negative_cost_services": int((v < 0).sum()),
    }


def long_run_change() -> dict:
    """Change since 2011 Q1 in the corridors observed at both ends, so new corridors cannot drive it."""
    d = query(f"""
        select corridor_key, period_key, avg_total_cost_pct as total, avg_fee_pct as fee,
            avg_fx_margin_pct as fx, is_amount_comparable
        from fct_corridor_summary where amount_usd = 200 and period_key in ('2011_1Q', '{HEADLINE_PERIOD}')""")
    wide = d.pivot(index="corridor_key", columns="period_key")
    both = wide.dropna(subset=[("total", "2011_1Q"), ("total", HEADLINE_PERIOD)])
    out = {}
    for label, sample in (
        ("all_matched_corridors", both),
        (
            "matched_and_amount_still_comparable",
            both[both[("is_amount_comparable", HEADLINE_PERIOD)].astype(bool)],
        ),
    ):
        change = pd.DataFrame(
            {
                m: (sample[(m, HEADLINE_PERIOD)] - sample[(m, "2011_1Q")]).astype(float)
                for m in ("total", "fee", "fx")
            }
        ).reset_index()
        out[label] = {
            "corridors": len(sample),
            "average_2011q1": float(sample[("total", "2011_1Q")].mean()),
            "average_2025q3": float(sample[("total", HEADLINE_PERIOD)].mean()),
            "change_pts": {m: float(change[m].mean()) for m in ("total", "fee", "fx")},
            "change_ci95": {
                m: cluster_bootstrap_mean(change, m, "corridor_key") for m in ("total", "fee", "fx")
            },
            "corridors_cheaper_now": float((change["total"] < 0).mean()),
        }
    return out


def comparisons() -> dict:
    """Same corridor, same quarter, last four observed quarters, averaged to one gap per corridor."""
    cells = query("""
        select f.corridor_key, f.period_key, f.amount_usd,
            avg(total_cost_pct) filter (where comparison_group = 'Bank') as bank,
            avg(total_cost_pct) filter (where comparison_group = 'Money transfer operator') as mto,
            avg(total_cost_pct) filter (where digital_status = 'Digital') as digital,
            avg(total_cost_pct) filter (where digital_status = 'Not digital') as not_digital
        from fct_transfer_pricing f join dim_provider_type using (provider_type_key)
        join dim_service using (service_key) join dim_date d using (period_key)
        where is_comparable and d.recency <= 4 group by all""")
    cells["bank_minus_mto"] = cells["bank"] - cells["mto"]
    cells["digital_minus_not_digital"] = cells["digital"] - cells["not_digital"]
    results = {}
    for amount in (200, 500):
        by_corridor = cells[cells["amount_usd"] == amount].groupby("corridor_key")
        for name in ("bank_minus_mto", "digital_minus_not_digital"):
            results[f"{name}_at_{amount}"] = paired_summary(by_corridor[name].mean())
    size = query("""
        select a.corridor_key, avg(b.total_cost_pct - a.total_cost_pct) as gap
        from fct_transfer_pricing a
        join fct_transfer_pricing b on a.service_id = b.service_id and b.amount_usd = 500
        join dim_date d on a.period_key = d.period_key
        where a.amount_usd = 200 and a.is_comparable and b.is_comparable and d.recency <= 4
        group by 1 order by 1""")
    results["cost_at_500_minus_200"] = paired_summary(size["gap"])
    adjusted = multipletests([r["wilcoxon_p"] for r in results.values()], method="holm")[1]
    for result, p in zip(results.values(), adjusted, strict=True):
        result["wilcoxon_p_holm"] = float(p)
    return results


def service_regression() -> dict:
    """What goes with higher cost among services competing in the same corridor and quarter."""
    d = query("""
        select f.corridor_key, f.corridor_key || f.period_key as market, f.total_cost_pct,
            (comparison_group = 'Bank')::int as bank,
            (comparison_group = 'Post office or partnership')::int as post_office,
            (access_channel = 'Online')::int as started_online,
            (payment_method = 'Cash')::int as paid_in_cash,
            (payment_method = 'Card')::int as paid_by_card,
            (receiving_method = 'Cash')::int as received_in_cash,
            (receiving_method = 'Mobile wallet')::int as received_in_mobile_wallet,
            (speed_order >= 4)::int as takes_two_days_or_more
        from fct_transfer_pricing f join dim_provider_type using (provider_type_key)
        join dim_service using (service_key) join dim_date d using (period_key)
        where is_comparable and amount_usd = 200 and d.recency <= 4""")
    names = [c for c in d.columns if c not in ("corridor_key", "market", "total_cost_pct")]
    out = {}
    low, high = d["total_cost_pct"].quantile([0.01, 0.99])
    for label, cost in (
        ("ols", d["total_cost_pct"]),
        ("winsorised_1_99", d["total_cost_pct"].clip(low, high)),
    ):
        data = d.assign(cost=cost)
        flat = within(data, ["cost", *names], ["market"])
        out[label] = clustered_ols(
            flat["cost"], flat[names], d["corridor_key"], d["market"].nunique()
        )
    return out


def provider_count_regression() -> dict:
    """Do corridors get cheaper in the quarters when more providers are observed?"""
    d = query("""
        select corridor_key, period_key, median_provider_cost_pct as cost, ln(provider_count) as log_providers
        from fct_corridor_summary join dim_date using (period_key)
        where amount_usd = 200 and is_amount_comparable and year >= 2016""")
    pooled = within(d, ["cost", "log_providers"], ["period_key"])
    fixed = within(d, ["cost", "log_providers"], ["corridor_key", "period_key"])
    return {
        "between_corridors": clustered_ols(
            pooled["cost"], pooled[["log_providers"]], d["corridor_key"], d["period_key"].nunique()
        ),
        "within_corridor_over_time": clustered_ols(
            fixed["cost"],
            fixed[["log_providers"]],
            d["corridor_key"],
            d["corridor_key"].nunique() + d["period_key"].nunique() - 1,
        ),
        "reading": "Coefficient on ln(providers). Multiply by 0.693 for a doubling.",
    }


def regional_differences() -> list[dict]:
    """Each receiving region against all others, one value per corridor, Holm-adjusted."""
    d = query("""
        select c.receiving_region as region, avg(f.avg_total_cost_pct) as cost
        from fct_corridor_summary f join dim_corridor c using (corridor_key)
        join dim_date d using (period_key)
        where f.amount_usd = 200 and f.is_amount_comparable and d.recency <= 4
        group by f.corridor_key, 1""")
    rows = []
    for region, values in d.groupby("region")["cost"]:
        rest = d.loc[d["region"] != region, "cost"]
        rows.append(
            {
                "region": region,
                "corridors": len(values),
                "median_cost_pct": float(values.median()),
                "median_elsewhere_pct": float(rest.median()),
                "p_value": float(st.mannwhitneyu(values, rest).pvalue),
            }
        )
    for row, p in zip(
        rows, multipletests([r["p_value"] for r in rows], method="holm")[1], strict=True
    ):
        row["p_value_holm"] = float(p)
    return sorted(rows, key=lambda r: -r["median_cost_pct"])


def persistence() -> dict:
    """Rank correlation of corridor cost with itself 1, 4 and 8 observed quarters later."""
    d = query("""
        select corridor_key, period_index, round(avg_total_cost_pct, 9) as cost
        from fct_corridor_summary join dim_date using (period_key)
        where amount_usd = 200 and is_amount_comparable and year >= 2016""")
    wide = d.pivot(index="corridor_key", columns="period_index", values="cost")
    out = {}
    for lag in (1, 4, 8):
        values = [
            wide[[t, t + lag]].dropna().corr(method="spearman").iloc[0, 1]
            for t in wide.columns
            if t + lag in wide.columns
        ]
        out[f"spearman_lag_{lag}"] = {
            "average": float(np.mean(values)),
            "quarter_pairs": len(values),
        }
    return out


def amount_band_sensitivity() -> list[dict]:
    """How the like-for-like average moves with the band that defines "about US$200"."""
    d = query("""
        select total_cost_pct, amount_real_usd, receiving_region = 'Sub-Saharan Africa' as ssa
        from fct_transfer_pricing join dim_corridor using (corridor_key) join dim_date using (period_key)
        where is_headline and is_headline_period""")
    rows = []
    for band in (0.15, 0.20, 0.25, 0.30, 0.35):
        near = d[(d["amount_real_usd"] / 200 - 1).abs() <= band]
        rows.append(
            {
                "band": band,
                "services": len(near),
                "average_pct": float(near["total_cost_pct"].mean()),
                "sub_saharan_africa_pct": float(near.loc[near["ssa"], "total_cost_pct"].mean()),
            }
        )
    return rows


def run() -> dict:
    results = {
        "seed": SEED,
        "bootstrap_draws": DRAWS,
        "distribution_latest_quarter": distribution(),
        "change_since_2011": long_run_change(),
        "paired_comparisons": comparisons(),
        "service_regression": service_regression(),
        "provider_count_regression": provider_count_regression(),
        "receiving_regions": regional_differences(),
        "persistence": persistence(),
        "amount_band_sensitivity": amount_band_sensitivity(),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "statistics.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    log.info("wrote statistics.json")
    return results


if __name__ == "__main__":
    run()
