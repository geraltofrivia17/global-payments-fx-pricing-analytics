"""Would the opportunity score have pointed at corridors that stayed open? See docs/backtest_protocol.md.

Every ranking is rebuilt from surveys up to its own starting point. `snapshot` receives the full
history and cuts it itself, so the test that edits later surveys can prove nothing leaks back.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .config import RESULTS_DIR, SEED, WAREHOUSE, get_logger
from .opportunity import FACTORS, percentile
from .stats import DRAWS, interval, query

log = get_logger("backtest")
TOP = 20
ORIGINS = [f"{year}_2Q" for year in range(2015, 2025)]
HOLDOUT = ORIGINS[-3:]
BAND, MIN_PROVIDERS, MAX_DISTORTED, RECENT, PERSISTENCE = 0.30, 4, 0.05, 4, 12
HEADLINE, RIVAL = "Evidence-led", "Cost alone"
MEASURES = ["cost", "best_three", "gap", "providers", "spread", "fee", "fx", "total"]


def load(warehouse=WAREHOUSE) -> dict[str, pd.DataFrame]:
    summary = query(
        """
        select s.corridor_key, c.corridor_name, c.sending_iso3, c.receiving_iso3, d.period_index, d.period_key, d.year,
            s.median_provider_cost_pct as cost, s.best_three_cost_pct as best_three, s.customer_gap_pts as gap,
            s.provider_count::double as providers, s.iqr_total_cost_pts as spread, s.avg_fee_pct as fee,
            s.avg_fx_margin_pct as fx, s.avg_total_cost_pct as total, s.distorted_share as distorted,
            (s.premium_to_corridor_median_pts > 1e-9)::int as above_median
        from fct_corridor_summary s join dim_corridor c using (corridor_key) join dim_date d using (period_key)
        where s.amount_usd = 200 order by s.corridor_key, d.period_index""",
        warehouse,
    )
    # What each sender's survey amount is in its own currency, and official rates by year
    amounts = query(
        """
        select corridor_key, period_key, sending_iso3, sending_currency, median(amount_lcu) as amount_lcu
        from fct_transfer_pricing where amount_usd = 200 and is_headline and not is_currency_label_suspect
        group by corridor_key, period_key, sending_iso3, sending_currency
        -- A few corridors are quoted in two currencies. The one used by most services counts.
        qualify row_number() over (partition by corridor_key, period_key order by count(*) desc, sending_currency) = 1""",
        warehouse,
    )
    rates = query("select iso3, year, lcu_per_usd from raw.wdi_exchange_rates", warehouse)
    inflows = query(
        """
        select coalesce(a.iso3, c.iso3) as receiving_iso3, r.year, max(r.usd_million) as inflow
        from staging.stg_wb__remittance_inflows r
        left join seeds.flow_country_aliases a on a.country_name = r.country_name
        left join staging.stg_rpw__countries c on c.country_name = r.country_name and c.iso3 <> 'ZAR'
        where coalesce(a.iso3, c.iso3) is not null group by all""",
        warehouse,
    )
    weights = query("select * from seeds.scoring_weights", warehouse).pivot(
        index="scenario", columns="component", values="weight"
    )[FACTORS]
    summary = summary.merge(
        amounts.drop(columns="sending_iso3"), on=["corridor_key", "period_key"], how="left"
    )
    return {"summary": summary, "rates": rates, "inflows": inflows, "weights": weights}


def real_amount(rows: pd.DataFrame, rates: pd.DataFrame) -> pd.Series:
    """US$ value of the survey amount at the official rate of the last complete year before the survey."""
    known = (
        rates.astype({"year": "int64"})
        .sort_values("year")
        .rename(columns={"year": "rate_year", "iso3": "sending_iso3"})
    )
    left = rows[["sending_iso3", "sending_currency", "amount_lcu", "year"]].copy()
    left["last_complete"] = left["year"].astype("int64") - 1
    left["order"] = np.arange(len(left))
    merged = pd.merge_asof(
        left.sort_values("last_complete"),
        known,
        left_on="last_complete",
        right_on="rate_year",
        by="sending_iso3",
        direction="backward",
    ).sort_values("order")
    value = merged["amount_lcu"] / merged["lcu_per_usd"]
    return value.where(merged["sending_currency"] != "USD", merged["amount_lcu"]).to_numpy()


def snapshot(data: dict[str, pd.DataFrame], origin: int) -> pd.DataFrame:
    """Factors and rule values for every corridor eligible at `origin`, from surveys up to it."""
    past = data["summary"][data["summary"]["period_index"] <= origin]
    recent = past[past["period_index"] > origin - RECENT].copy()
    recent["real_usd"] = real_amount(recent, data["rates"])
    recent["near"] = (recent["real_usd"] / 200 - 1).abs() <= BAND
    frame = recent.groupby("corridor_key").agg(
        surveys=("period_index", "size"),
        near=("near", "all"),
        distorted=("distorted", "mean"),
        receiving_iso3=("receiving_iso3", "first"),
        corridor_name=("corridor_name", "first"),
        **{m: (m, "mean") for m in MEASURES},
    )
    lately = past[past["period_index"] > origin - PERSISTENCE]
    frame["persistence"] = lately.groupby("corridor_key")["above_median"].mean()
    frame["latest_cost"] = past[past["period_index"] == origin].set_index("corridor_key")["cost"]
    year = int(past.loc[past["period_index"] == origin, "year"].iloc[0])
    known = data["inflows"][data["inflows"]["year"].between(year - 4, year - 2)].sort_values("year")
    frame["inflow"] = frame["receiving_iso3"].map(known.groupby("receiving_iso3")["inflow"].last())
    keep = (
        (frame["surveys"] == RECENT) & frame["near"] & (frame["distorted"].round(9) <= MAX_DISTORTED)
        & (frame["providers"] >= MIN_PROVIDERS) & frame["inflow"].notna()
    )  # fmt: skip
    return frame[keep].sort_index().copy()


def rules(frame: pd.DataFrame, weights: pd.DataFrame) -> pd.DataFrame:
    """One column of scores per rule. Higher means more attractive."""
    rounded = frame.round(9)
    parts = pd.DataFrame(
        {
            "cost_level": percentile(rounded["cost"]),
            "persistence": percentile(rounded["persistence"]),
            "customer_gap": percentile(rounded["gap"]),
            "low_competition": percentile(-rounded["providers"]),
            "market_size": percentile(rounded["inflow"]),
        },
        index=frame.index,
    )
    out = parts @ weights.T
    out["Equal weights"] = parts.mean(axis=1)
    out["Cost alone"] = parts["cost_level"]
    out["Customer gap alone"] = parts["customer_gap"]
    out["Price spread alone"] = percentile(rounded["spread"])
    out["Fewest providers alone"] = parts["low_competition"]
    out["Market size alone"] = parts["market_size"]
    out["Latest survey's cost"] = percentile(rounded["latest_cost"])
    return out


def top(scores: pd.Series) -> pd.Index:
    """The 20 highest. The corridor code settles ties, so the list never depends on row order."""
    return (
        scores.round(9).reset_index(name="s")
        .sort_values(["s", "corridor_key"], ascending=[False, True])["corridor_key"].iloc[:TOP]
    )  # fmt: skip


def outcome(data: dict[str, pd.DataFrame], universe: pd.Index, when: int) -> pd.DataFrame:
    """What the starting list looked like `when`. Unmeasurable corridors are left as missing."""
    later = data["summary"][data["summary"]["period_index"] == when].copy()
    later["near"] = (real_amount(later, data["rates"]) / 200 - 1 <= BAND) & (
        real_amount(later, data["rates"]) / 200 - 1 >= -BAND
    )
    later = later.set_index("corridor_key").reindex(universe)
    reason = pd.Series("Measured", index=universe)
    reason[later["distorted"] > MAX_DISTORTED] = "Distorted rate"
    reason[later["near"].eq(False)] = "Survey amount shrank"
    reason[later["providers"] < MIN_PROVIDERS] = "Fewer than four providers"
    reason[later["cost"].isna()] = "Left the survey"
    seen = later[reason == "Measured"]
    result = pd.DataFrame(index=universe)
    result["status"] = reason
    for m in MEASURES:
        result[f"later_{m}"] = seen[m]
    result["opening"] = (
        (seen["cost"] >= seen["cost"].quantile(0.75)) & (seen["gap"] >= seen["gap"].median())
    ).astype(float)
    result["expensive_best_three"] = (
        seen["best_three"] >= seen["best_three"].quantile(0.75)
    ).astype(float)
    for m in ("cost", "best_three", "gap"):
        result[f"{m}_premium"] = seen[m] - seen[m].median()
    return result


def evaluate(
    data: dict[str, pd.DataFrame], origins: list[str]
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """One row per starting point and corridor, with every rule's pick flag and the outcomes."""
    index = data["summary"].drop_duplicates("period_key").set_index("period_key")["period_index"]
    last = int(index.max())
    rows, skill = [], []
    for period in origins:
        start = int(index[period])
        frame = snapshot(data, start)
        scores = rules(frame, data["weights"])
        block = frame.join(outcome(data, frame.index, start + 4))
        block["opening_2y"] = (
            outcome(data, frame.index, start + 8)["opening"] if start + 8 <= last else np.nan
        )
        for rule in scores:
            block[f"pick|{rule}"] = frame.index.isin(top(scores[rule]))
            both = pd.DataFrame({"s": scores[rule], "y": block["later_cost"]}).dropna()
            skill.append(
                {
                    "origin": period,
                    "rule": rule,
                    "rank_correlation": both.round(9).corr("spearman").iloc[0, 1],
                }
            )
        rows.append(block.assign(origin=period).reset_index())
    return pd.concat(rows, ignore_index=True), pd.DataFrame(skill)


def hit_rate(panel: pd.DataFrame, rule: str, column: str = "opening") -> float:
    return float(panel.loc[panel[f"pick|{rule}"], column].mean())


def difference_interval(panel: pd.DataFrame, first: str, second: str) -> list[float]:
    """95% interval for the difference in hit rate, resampling corridors with all their years."""
    seen = panel.dropna(subset=["opening"])
    pieces = pd.DataFrame({"corridor": seen["corridor_key"]})
    for i, rule in enumerate((first, second)):
        pieces[f"hit{i}"] = seen[f"pick|{rule}"] * seen["opening"]
        pieces[f"n{i}"] = seen[f"pick|{rule}"].astype(float)
    grouped = pieces.groupby("corridor").sum().to_numpy()
    rng = np.random.default_rng(SEED)
    t = grouped[rng.integers(0, len(grouped), size=(DRAWS, len(grouped)))].sum(axis=1)
    return interval(t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3])


def table(panel: pd.DataFrame, skill: pd.DataFrame) -> list[dict]:
    chance = float(panel["opening"].mean())
    rows = [
        {
            "rule": "Chance",
            "hit_rate": chance,
            "picks_measured": int(panel["opening"].notna().sum()),
        }
    ]
    for rule in [c.split("|")[1] for c in panel if c.startswith("pick|")]:
        picked = panel[panel[f"pick|{rule}"]]
        missing = picked["opening"].isna()
        rows.append(
            {
                "rule": rule,
                "picks": len(picked),
                "picks_measured": int((~missing).sum()),
                "picks_open": int(picked["opening"].sum()),
                "hit_rate": float(picked["opening"].mean()),
                "hit_rate_if_missing_failed": float(picked["opening"].fillna(0).mean()),
                "hit_rate_if_missing_succeeded": float(picked["opening"].fillna(1).mean()),
                "hit_rate_two_years": float(picked["opening_2y"].mean()),
                "cost_premium_pts": float(picked["cost_premium"].mean()),
                "gap_premium_pts": float(picked["gap_premium"].mean()),
                "three_cheapest_still_expensive": float(picked["expensive_best_three"].mean()),
                "rank_correlation": float(
                    skill.loc[skill["rule"] == rule, "rank_correlation"].mean()
                ),
            }
        )
    return sorted(rows, key=lambda r: -r["hit_rate"])


def yearly(panel: pd.DataFrame) -> list[dict]:
    """Counts behind every rate, by starting year. Chance is every corridor on the starting list."""
    seen = panel.dropna(subset=["opening"])
    flags = {c.split("|")[1]: seen[c] for c in panel if c.startswith("pick|")}
    flags["Chance"] = pd.Series(True, index=seen.index)
    return [
        {
            "rule": rule,
            "origin": origin,
            "held_back": origin in HOLDOUT,
            "measured": int(len(part)),
            "still_open": int(part["opening"].sum()),
        }
        for rule, flag in flags.items()
        for origin, part in seen[flag.astype(bool)].groupby("origin")
    ]


def changes(panel: pd.DataFrame) -> list[dict]:
    """How picked corridors moved over the year, next to the rest of the starting list."""
    rows = []
    picked = panel[f"pick|{HEADLINE}"]
    for m in ("cost", "best_three", "gap", "fee", "fx", "spread", "providers"):
        move = panel[f"later_{m}"] - panel[m]
        pairs = pd.DataFrame({"c": panel["corridor_key"], "p": picked, "v": move}).dropna()
        sums = pd.DataFrame(
            {"a": pairs["v"] * pairs["p"], "na": pairs["p"], "b": pairs["v"] * ~pairs["p"], "nb": ~pairs["p"]}
        ).astype(float).groupby(pairs["c"]).sum().to_numpy()  # fmt: skip
        rng = np.random.default_rng(SEED)
        t = sums[rng.integers(0, len(sums), size=(DRAWS, len(sums)))].sum(axis=1)
        rows.append(
            {
                "measure": m,
                "start_picked": float(panel.loc[picked, m].mean()),
                "start_others": float(panel.loc[~picked, m].mean()),
                "change_picked": float(pairs.loc[pairs["p"], "v"].mean()),
                "change_others": float(pairs.loc[~pairs["p"], "v"].mean()),
                "difference_ci95": interval(t[:, 0] / t[:, 1] - t[:, 2] / t[:, 3]),
            }
        )
    return rows


def run(origins: list[str] | None = None) -> dict:
    data = load()
    panel, skill = evaluate(data, origins or ORIGINS)
    parts = {
        "all": ORIGINS,
        "development": [o for o in ORIGINS if o not in HOLDOUT],
        "holdout": HOLDOUT,
    }
    others = [c.split("|")[1] for c in panel if c.startswith("pick|") and not c.endswith(HEADLINE)]
    result = {
        "protocol": "docs/backtest_protocol.md",
        "top": TOP,
        "starting_points": [
            {
                "origin": o,
                "period": "holdout" if o in HOLDOUT else "development",
                "eligible": int((panel["origin"] == o).sum()),
                "chance": float(panel.loc[panel["origin"] == o, "opening"].mean()),
                "headline": hit_rate(panel[panel["origin"] == o], HEADLINE),
                "rival": hit_rate(panel[panel["origin"] == o], RIVAL),
                "equal_weights": hit_rate(panel[panel["origin"] == o], "Equal weights"),
                "gap_alone": hit_rate(panel[panel["origin"] == o], "Customer gap alone"),
                "distinct_picks_shared": int(
                    (panel.loc[panel["origin"] == o, f"pick|{HEADLINE}"]
                     & panel.loc[panel["origin"] == o, f"pick|{RIVAL}"]).sum()
                ),
            }
            for o in panel["origin"].unique()
        ],
        "yearly": yearly(panel),
        "attrition": panel["status"].value_counts().to_dict(),
        "results": {
            name: table(panel[panel["origin"].isin(some)], skill[skill["origin"].isin(some)])
            for name, some in parts.items()
            if panel["origin"].isin(some).any()
        },
        "headline_minus_others": {
            other: {
                "difference": hit_rate(panel, HEADLINE) - hit_rate(panel, other),
                "ci95": difference_interval(panel, HEADLINE, other),
            }
            for other in others
        },
        "against_cost_alone": [
            {
                "rule": rule,
                "difference": hit_rate(panel, rule) - hit_rate(panel, RIVAL),
                "ci95": difference_interval(panel, rule, RIVAL),
                "picks_in_common": int((panel[f"pick|{rule}"] & panel[f"pick|{RIVAL}"]).sum()),
                **{
                    f"if_missing_{name}": {
                        "difference": hit_rate(filled, rule) - hit_rate(filled, RIVAL),
                        "ci95": difference_interval(filled, rule, RIVAL),
                    }
                    for name, filled in (
                        ("failed", panel.assign(opening=panel["opening"].fillna(0))),
                        ("succeeded", panel.assign(opening=panel["opening"].fillna(1))),
                    )
                },
            }
            for rule in ("Customer affordability", "Latest survey's cost", HEADLINE)
            if f"pick|{rule}" in panel
        ],
        "changes_over_the_year": changes(panel),
    }  # fmt: skip
    rival = result["headline_minus_others"][RIVAL]
    if origins is None:
        late = panel[panel["origin"].isin(HOLDOUT)]
        result["decision"] = {
            "interval_above_zero": rival["ci95"][0] > 0,
            "ahead_in_holdout": hit_rate(late, HEADLINE) > hit_rate(late, RIVAL),
        }
        result["decision"]["adds_information_beyond_cost"] = all(result["decision"].values())
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        (RESULTS_DIR / "backtest.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
        flags = [c for c in panel if c.startswith("pick|")]
        picks = panel[panel[flags].any(axis=1)]
        picks[["origin", "corridor_key", "corridor_name", "status", "cost", "gap", "later_cost", "later_gap", "opening", *flags]].rename(
            columns=lambda c: c.replace("pick|", "picked by ")
        ).to_csv(RESULTS_DIR / "backtest_picks.csv", index=False, float_format="%.4f")  # fmt: skip
        log.info(
            "evidence-led %.0f%%, cost alone %.0f%%, chance %.0f%%",
            *(
                100 * v
                for v in (
                    hit_rate(panel, HEADLINE),
                    hit_rate(panel, RIVAL),
                    panel["opening"].mean(),
                )
            ),
        )
    return result


if __name__ == "__main__":
    run()
