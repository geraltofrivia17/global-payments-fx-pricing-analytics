"""Multivariate and panel models. Writes reports/results/regression.json and docs/regression.md.

Three questions: what goes with a higher fee, margin or total among services competing for the same
customer; how much of the fall in cost remains when the same services are followed; and whether
corridors get cheaper when more providers are observed. Everything here is an association.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
import statsmodels.api as sm
from scipy import stats as st
from statsmodels.stats.diagnostic import het_breuschpagan
from statsmodels.stats.outliers_influence import variance_inflation_factor

from .config import RESULTS_DIR, get_logger
from .stats import clustered_ols, query, within

log = get_logger("regression")
FEATURES = {
    "bank": "Bank, against money transfer operator",
    "bank_mto": "Bank and operator partnership",
    "post_office": "Post office",
    "mobile_operator": "Mobile operator",
    "started_online": "Started online",
    "paid_in_cash": "Paid in cash, against bank account",
    "paid_by_card": "Paid by card",
    "received_in_cash": "Received in cash, against bank account",
    "received_in_mobile_wallet": "Received in mobile wallet",
    "takes_two_days_or_more": "Takes two days or more",
}
OUTCOMES = {"total": "Total cost", "fee": "Fee", "fx": "FX margin, where money is converted"}


def services() -> pd.DataFrame:
    return query("""
        select f.corridor_key, f.sending_iso3, f.provider_key, f.corridor_key || f.period_key as market, amount_usd,
            f.total_cost_pct as total, f.fee_pct as fee, f.fx_margin_pct as fx, fx_status = 'Converted' as converted,
            (comparison_group = 'Bank')::int as bank,
            (comparison_group = 'Bank and MTO partnership')::int as bank_mto,
            (comparison_group = 'Post office or partnership')::int as post_office,
            (comparison_group = 'Mobile operator')::int as mobile_operator,
            (access_channel = 'Online')::int as started_online, (digital_status = 'Digital')::int as digital,
            (payment_method = 'Cash')::int as paid_in_cash, (payment_method = 'Card')::int as paid_by_card,
            (receiving_method = 'Cash')::int as received_in_cash,
            (receiving_method = 'Mobile wallet')::int as received_in_mobile_wallet,
            (speed_order >= 4)::int as takes_two_days_or_more
        from fct_transfer_pricing f join dim_provider_type using (provider_type_key)
        join dim_service using (service_key) join dim_date d using (period_key)
        where is_comparable and d.recency <= 4 order by f.quote_key""")


def fit(d: pd.DataFrame, outcome: str, names: list[str], cluster: str = "corridor_key") -> dict:
    flat = within(d, [outcome, *names], ["market"])
    return clustered_ols(flat[outcome], flat[names], d[cluster], d["market"].nunique())


def two_way(d: pd.DataFrame, outcome: str, names: list[str]) -> dict[str, list[float]]:
    """Intervals that allow errors to move together by corridor and by provider (Cameron-Gelbach-Miller)."""
    both = d.assign(both=d["corridor_key"] + d["provider_key"])
    by = [fit(both, outcome, names, c)["coefficients"] for c in ("corridor_key", "provider_key", "both")]  # fmt: skip
    critical = st.t.ppf(0.975, min(d["corridor_key"].nunique(), d["provider_key"].nunique()) - 1)
    out = {}
    for n in names:
        a, b, c = (m[n]["std_error"] ** 2 for m in by)
        # The combined variance can fall below either part by chance; the larger part is then used
        error = np.sqrt(max(a + b - c, a, b))
        beta = by[0][n]["estimate"]
        out[n] = [float(beta - critical * error), float(beta + critical * error)]
    return out


def leave_out(d: pd.DataFrame, outcome: str, names: list[str], target: str, group: str) -> dict:
    """Refit without each of the 25 largest groups in turn: does one of them carry the result?"""
    found = {}
    for value in d[group].value_counts().index[:25]:
        rest = d[d[group] != value]
        flat = within(rest, [outcome, *names], ["market"])
        beta, *_ = np.linalg.lstsq(flat[names].to_numpy(), flat[outcome].to_numpy(), rcond=None)
        found[value] = float(beta[names.index(target)])
    low, high = min(found, key=found.get), max(found, key=found.get)
    return {"lowest": [low, found[low]], "highest": [high, found[high]]}


def diagnostics(d: pd.DataFrame, outcome: str, names: list[str]) -> dict:
    flat = within(d, [outcome, *names], ["market"])
    x, y = flat[names].to_numpy(), flat[outcome].to_numpy()
    beta, *_ = np.linalg.lstsq(x, y, rcond=None)
    residual = y - x @ beta
    scaled = residual / residual.std()
    test = het_breuschpagan(residual, sm.add_constant(x))
    return {
        "within_r_squared": float(1 - residual.var() / y.var()),
        "variance_inflation": {
            n: float(variance_inflation_factor(x, i)) for i, n in enumerate(names)
        },
        "residual_skewness": float(st.skew(residual)),
        "residual_excess_kurtosis": float(st.kurtosis(residual)),
        "share_beyond_4_sd": float((np.abs(scaled) > 4).mean()),
        "breusch_pagan_p": float(test[1]),
        "residual_sd_pts": float(residual.std()),
        "residual_sd_bank_pts": float(residual[d["bank"].to_numpy() == 1].std()),
        "residual_sd_other_pts": float(residual[d["bank"].to_numpy() == 0].std()),
    }


def service_models() -> dict:
    everything = services()
    d = everything[everything["amount_usd"] == 200].reset_index(drop=True)
    names = list(FEATURES)
    out = {"models": {}, "baselines": {}}
    for outcome, label in OUTCOMES.items():
        part = d[d["converted"]].reset_index(drop=True) if outcome == "fx" else d
        model = fit(part, outcome, names)
        wide = two_way(part, outcome, names)
        for n in names:
            model["coefficients"][n]["ci95_two_way"] = wide[n]
        out["models"][outcome] = {"label": label, **model, "diagnostics": diagnostics(part, outcome, names)}  # fmt: skip
        # The same gap, described three ways: raw, inside the market, and with other features equal
        out["baselines"][outcome] = {
            n: {
                "raw_gap": float(part.loc[part[n] == 1, outcome].mean() - part.loc[part[n] == 0, outcome].mean()),
                "within_market": fit(part, outcome, [n])["coefficients"][n]["estimate"],
                "all_features": model["coefficients"][n]["estimate"],
            }
            for n in ("bank", "started_online", "received_in_cash")
        }  # fmt: skip
    out["digital_instead_of_parts"] = {
        o: fit(d[d["converted"]].reset_index(drop=True) if o == "fx" else d, o, ["bank", "bank_mto", "post_office", "mobile_operator", "digital", "takes_two_days_or_more"])["coefficients"]["digital"]
        for o in OUTCOMES
    }  # fmt: skip

    low, high = d["total"].quantile([0.01, 0.99])
    five = everything[everything["amount_usd"] == 500].reset_index(drop=True)
    flat = within(d, ["total", *names], ["market"])
    huber = sm.RLM(flat["total"], flat[names], M=sm.robust.norms.HuberT()).fit()
    log_cost = d.assign(total=np.log1p(d["total"].clip(lower=0)))
    variants = {
        "Main model": fit(d, "total", names),
        "Extreme 1% at each end capped": fit(d.assign(total=d["total"].clip(low, high)), "total", names),
        "US$500 instead of US$200": fit(five, "total", names),
        "Logarithm of cost, in %": fit(log_cost, "total", names),
    }  # fmt: skip
    out["sensitivity"] = {
        label: {n: m["coefficients"][n]["estimate"] for n in ("bank", "started_online")}
        for label, m in variants.items()
    }
    for n in ("bank", "started_online"):
        value = out["sensitivity"]["Logarithm of cost, in %"][n]
        out["sensitivity"]["Logarithm of cost, in %"][n] = float(100 * (np.exp(value) - 1))
    out["sensitivity"]["Outliers down-weighted (Huber)"] = {
        n: float(huber.params[n]) for n in ("bank", "started_online")
    }
    out["leave_one_out"] = {
        n: {g: leave_out(d, "total", names, n, g) for g in ("sending_iso3", "provider_key")}
        for n in ("bank", "started_online")
    }
    return out


def same_service_trend() -> dict:
    """Quarter effects when each service is compared only with itself.

    A service is one provider, type, corridor, payment, channel, receiving method and speed. The
    plain average mixes price changes with changes in what was surveyed; this removes the second.
    """
    d = query("""
        select f.corridor_key, f.corridor_key || f.provider_key || f.provider_type_key || f.service_key as service,
            f.period_key, d.period_index, avg(total_cost_pct) as total, avg(fee_pct) as fee, avg(fx_margin_pct) as fx
        from fct_transfer_pricing f join dim_date d using (period_key)
        where is_comparable and amount_usd = 200 and has_payment_detail group by all order by service, period_index""")
    periods = sorted(d["period_key"].unique())
    dummies = {f"q{p}": (d["period_key"] == p).astype(float) for p in periods[1:]}
    wide = pd.concat([d, pd.DataFrame(dummies)], axis=1)
    out = {"periods": periods, "service_quarters": len(d), "services": int(d["service"].nunique())}
    lives = d.groupby("service")["period_key"].nunique()
    out["services_seen_once"] = float((lives == 1).mean())
    out["services_seen_at_both_ends"] = int(
        d[d["period_key"].isin([periods[0], periods[-1]])].groupby("service")["period_key"].nunique().eq(2).sum()
    )  # fmt: skip
    flat = within(wide, ["total", "fee", "fx", *dummies], ["service"])
    for outcome in OUTCOMES:
        model = clustered_ols(
            flat[outcome], flat[list(dummies)], d["corridor_key"], out["services"]
        )
        plain = d.groupby("period_key")[outcome].mean()
        out[outcome] = {
            "plain_change": float(plain.iloc[-1] - plain.iloc[0]),
            "same_service_change": model["coefficients"][f"q{periods[-1]}"],
            "path": [0.0] + [model["coefficients"][f"q{p}"]["estimate"] for p in periods[1:]],
            "plain_path": [float(v - plain.iloc[0]) for v in plain],
        }
    # Serial correlation of what the model leaves over: why errors are clustered by corridor
    x = flat[list(dummies)].to_numpy()
    beta, *_ = np.linalg.lstsq(x, flat["total"].to_numpy(), rcond=None)
    left = d[["service", "period_index"]].assign(e=flat["total"].to_numpy() - x @ beta)
    left["before"] = left.groupby("service")["e"].shift()
    left["gap"] = left.groupby("service")["period_index"].diff()
    pairs = left[left["gap"] == 1].dropna()
    out["residual_correlation_next_quarter"] = float(pairs["e"].corr(pairs["before"]))
    return out


def availability() -> dict:
    """Provider count and cost: between corridors, within a corridor, change on change, and leads."""
    d = query("""
        select corridor_key, period_key, period_index, ln(provider_count) as providers,
            median_provider_cost_pct as typical, best_three_cost_pct as cheapest_three, min_total_cost_pct as cheapest
        from fct_corridor_summary join dim_date using (period_key)
        where amount_usd = 200 and is_amount_comparable and year >= 2016 and distorted_share <= 0.05 order by 1, 3""")
    out = {}
    for outcome in ("typical", "cheapest_three", "cheapest"):
        pooled = within(d, [outcome, "providers"], ["period_key"])
        fixed = within(d, [outcome, "providers"], ["corridor_key", "period_key"])
        out[outcome] = {
            "between_corridors": clustered_ols(pooled[outcome], pooled[["providers"]], d["corridor_key"], d["period_key"].nunique())["coefficients"]["providers"],
            "within_corridor": clustered_ols(fixed[outcome], fixed[["providers"]], d["corridor_key"], d["corridor_key"].nunique() + d["period_key"].nunique() - 1)["coefficients"]["providers"],
        }  # fmt: skip
    g = d.groupby("corridor_key")
    d["step"] = g["period_index"].diff()
    d["change_cost"], d["change_providers"] = g["typical"].diff(), g["providers"].diff()
    moves = d[d["step"] == 1].dropna(subset=["change_cost", "change_providers"])
    flat = within(moves, ["change_cost", "change_providers"], ["period_key"])
    out["change_on_change"] = clustered_ols(flat["change_cost"], flat[["change_providers"]], moves["corridor_key"], moves["period_key"].nunique())["coefficients"]["change_providers"]  # fmt: skip
    # If entry lowered price, providers a year EARLIER should matter and providers a year LATER should not
    d["year_earlier"], d["year_later"] = g["providers"].shift(4), g["providers"].shift(-4)
    for name in ("year_earlier", "year_later"):
        part = d.dropna(subset=[name])
        flat = within(part, ["typical", name], ["corridor_key", "period_key"])
        out[f"providers_{name}"] = clustered_ols(flat["typical"], flat[[name]], part["corridor_key"], part["corridor_key"].nunique() + part["period_key"].nunique() - 1)["coefficients"][name]  # fmt: skip
    # All three at once, on the same corridor-quarters, so the comparison is fair
    names = ["year_earlier", "providers", "year_later"]
    part = d.dropna(subset=names)
    flat = within(part, ["typical", *names], ["corridor_key", "period_key"])
    joint = clustered_ols(flat["typical"], flat[names], part["corridor_key"], part["corridor_key"].nunique() + part["period_key"].nunique() - 1)  # fmt: skip
    out["joint_model"] = joint["coefficients"] | {"corridor_quarters": len(part)}
    out["corridor_quarters"], out["corridors"] = len(d), int(d["corridor_key"].nunique())
    return out


def run() -> dict:
    result = {
        "service_models": service_models(),
        "same_service_trend": same_service_trend(),
        "provider_availability": availability(),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "regression.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    log.info("wrote regression.json")
    return result


if __name__ == "__main__":
    run()
