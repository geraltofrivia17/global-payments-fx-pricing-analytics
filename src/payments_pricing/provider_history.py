"""How provider competitiveness changed. Writes reports/results/provider_history.json.

Two rules keep the comparisons fair. Levels compare a provider with the median provider in the same
corridor and quarter. Changes use matched corridors: the ones where the provider was surveyed in
both periods. A provider missing from the survey is "not observed". It is never read as an exit.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .config import RESULTS_DIR, SEED, get_logger
from .stats import DRAWS, interval, query

log = get_logger("provider_history")
MIN_CORRIDORS = 20  # Latest quarter, and each year shown
MIN_MATCHED = 15
BASE_YEAR = 2017  # First full year with payment and receiving details
STEP = 0.25  # Percentage points: smaller moves in fee or margin are treated as no change

SCALE = """
    select p.provider_name, count(*) as corridors from fct_provider_performance f
    join dim_provider p using (provider_key) join dim_date d using (period_key)
    where is_headline_period and amount_usd = 200 group by 1 having count(*) >= {n}"""


def boot(values: np.ndarray, summary=np.median) -> list[float]:
    rng = np.random.default_rng(SEED)
    picks = rng.integers(0, len(values), size=(DRAWS, len(values)))
    return interval(summary(values[picks], axis=1))


def latest_gaps() -> list[dict]:
    """Each main provider's gap in the latest survey, with its uncertainty and its extreme corridors.

    The middle corridor is the headline. The plain average and an average without the 5% lowest and
    highest corridors show how much single corridors would move the order.
    """
    gaps = query(f"""
        select p.provider_name, f.corridor_key, f.premium_to_median_pts as gap from fct_provider_performance f
        join dim_provider p using (provider_key) join dim_date using (period_key)
        join ({SCALE.format(n=MIN_CORRIDORS)}) using (provider_name)
        where is_headline_period and amount_usd = 200 order by 1, 2""")
    rows = []
    for name, part in gaps.groupby("provider_name"):
        values = part["gap"].to_numpy()
        cut = int(0.05 * len(values))
        rows.append(
            {
                "provider": name,
                "corridors": len(values),
                "gap": float(np.median(values)),
                "gap_ci95": boot(values),
                "average": float(values.mean()),
                "average_without_extremes": float(np.sort(values)[cut : len(values) - cut].mean()),
                "most_extreme": float(values[np.abs(values).argmax()]),
            }
        )
    return sorted(rows, key=lambda r: r["gap"])


def by_year() -> list[dict]:
    """One row per provider and year: position, price parts and how much of the world was covered."""
    return query(f"""
        with main as ({SCALE.format(n=MIN_CORRIDORS)}),
        quarter as (
            select p.provider_name, d.year, f.period_key, count(*) as corridors, count(distinct c.sending_iso3) as senders,
                median(f.premium_to_median_pts) as gap, 100 * avg(f.is_top_three::int) as top_three, 100 * avg(f.is_cheapest::int) as cheapest,
                avg(f.rank_on_total) as rank, median(f.best_offer_fee_pct) as fee, median(f.best_offer_fx_margin_pct) as fx
            from fct_provider_performance f join dim_provider p using (provider_key) join main m using (provider_name)
            join dim_date d using (period_key) join dim_corridor c using (corridor_key)
            where f.amount_usd = 200 and f.provider_count >= 4 group by all)
        select provider_name, year, round(avg(corridors)) as corridors, round(avg(senders)) as senders, avg(gap) as gap, avg(top_three) as top_three,
            avg(cheapest) as cheapest, avg(rank) as rank, avg(fee) as fee, avg(fx) as fx, count(*) as surveys
        from quarter group by all having avg(corridors) >= {MIN_CORRIDORS} order by 1, 2""").to_dict(
        "records"
    )


def matched_change() -> list[dict]:
    """The same provider in the same corridors, 2017 against the latest four surveys."""
    d = query(f"""
        with main as ({SCALE.format(n=MIN_CORRIDORS)})
        select p.provider_name, f.corridor_key, case when d.year = {BASE_YEAR} then 'before' else 'after' end as era,
            avg(f.premium_to_median_pts) as gap, avg(f.best_total_cost_pct) as price, avg(f.market_median_cost_pct) as market,
            avg(f.best_offer_fee_pct) as fee, avg(f.best_offer_fx_margin_pct) as fx
        from fct_provider_performance f join dim_provider p using (provider_key) join main using (provider_name)
        join dim_date d using (period_key) join fct_corridor_summary s using (period_key, corridor_key, amount_usd)
        where f.amount_usd = 200 and s.is_rankable and (d.year = {BASE_YEAR} or d.recency <= 4) group by all""")
    rows = []
    for name, part in d.groupby("provider_name"):
        wide = part.pivot(index="corridor_key", columns="era")
        ends = wide["gap"].reindex(columns=["before", "after"])
        both = wide[ends.notna().all(axis=1)]
        row = {
            "provider": name,
            "corridors_before": int(ends["before"].notna().sum()),
            "corridors_now": int(ends["after"].notna().sum()),
            "matched": len(both),
        }
        if len(both) >= MIN_MATCHED:
            for m in ("gap", "price", "market", "fee", "fx"):
                change = (both[(m, "after")] - both[(m, "before")]).to_numpy()
                row |= {f"{m}_change": float(np.median(change)), f"{m}_ci95": boot(change)}
            row |= {"gap_before": float(both[("gap", "before")].median()), "gap_now": float(both[("gap", "after")].median())}  # fmt: skip
        rows.append(row)
    return sorted(rows, key=lambda r: r.get("gap_now", 99))


def staying_cheap() -> dict:
    """Does a top-three place last? Same provider and corridor, four surveys apart, since 2016 Q2."""
    d = query("""
        with f as (
            select corridor_key, provider_key, d.period_index, d.year, rank_on_total, is_top_three, is_cheapest, provider_count, premium_to_median_pts as gap
            from fct_provider_performance join dim_date d using (period_key)
            where amount_usd = 200 and provider_count >= 6 and d.has_payment_detail)
        select a.*, b.is_top_three as later_top_three, b.is_cheapest as later_cheapest, b.gap as later_gap, b.rank_on_total as later_rank,
            b.provider_key is not null as seen_later
        from f a left join f b on a.corridor_key = b.corridor_key and a.provider_key = b.provider_key and b.period_index = a.period_index + 4
        where a.period_index + 4 <= (select max(period_index) from dim_date)""")
    seen = d[d["seen_later"]]
    top = seen[seen["is_top_three"]]
    flag = seen["later_top_three"].astype(float)

    def clustered(mask: pd.Series) -> list[float]:
        g = pd.DataFrame({"c": seen["corridor_key"], "hit": flag * mask, "n": mask.astype(float)}).groupby("c").sum().to_numpy()  # fmt: skip
        rng = np.random.default_rng(SEED)
        t = g[rng.integers(0, len(g), size=(DRAWS, len(g)))].sum(axis=1)
        return interval(100 * t[:, 0] / t[:, 1])

    corr = seen.groupby("year")[["gap", "later_gap"]].corr("spearman").iloc[0::2, 1]
    return {
        "pairs": len(seen),
        "top_three_kept": 100 * float(top["later_top_three"].mean()),
        "top_three_kept_ci95": clustered(seen["is_top_three"]),
        "reached_from_outside": 100 * float(flag[~seen["is_top_three"]].mean()),
        "cheapest_kept": 100 * float(seen.loc[seen["is_cheapest"], "later_cheapest"].mean()),
        "gap_rank_correlation": float(corr.mean()),
        "not_observed_a_year_later": 100 * float((~d["seen_later"]).mean()),
        "not_observed_if_top_three": 100 * float((~d.loc[d["is_top_three"], "seen_later"]).mean()),
        "not_observed_otherwise": 100 * float((~d.loc[~d["is_top_three"], "seen_later"]).mean()),
    }


def fee_cuts() -> dict:
    """When a service cuts its fee, does its margin rise? Same service, consecutive surveys."""
    d = query(f"""
        with s as (
            select f.corridor_key, f.provider_key, f.provider_type_key, f.service_key, d.period_index, d.year, median(amount_lcu) as amount,
                avg(fee_pct) as fee, avg(fx_margin_pct) as fx
            from fct_transfer_pricing f join dim_date d using (period_key)
            where amount_usd = 200 and is_comparable and fx_status = 'Converted' and d.has_payment_detail group by all),
        m as (
            select *, fee - lag(fee) over w as fee_move, fx - lag(fx) over w as fx_move, period_index - lag(period_index) over w as gap, amount = lag(amount) over w as same_amount
            from s window w as (partition by corridor_key, provider_key, provider_type_key, service_key order by period_index))
        select corridor_key, year, provider_key, fee_move, fx_move,
            case when fee_move <= -{STEP} then 'cut' when fee_move >= {STEP} then 'rise' else 'same' end as fee_step,
            (fx_move >= {STEP})::int as fx_up, (fx_move <= -{STEP})::int as fx_down
        from m where gap = 1 and same_amount""")

    def share(step: str, column: str) -> dict:
        part = d[d["fee_step"] == step]
        g = part.groupby("corridor_key")[column].agg(["sum", "count"]).to_numpy(float)
        rng = np.random.default_rng(SEED)
        t = g[rng.integers(0, len(g), size=(DRAWS, len(g)))].sum(axis=1)
        return {"share": 100 * float(part[column].mean()), "ci95": interval(100 * t[:, 0] / t[:, 1])}  # fmt: skip

    cuts = d[d["fee_step"] == "cut"]
    both = cuts[cuts["fx_up"] == 1]
    return {
        "threshold_pts": STEP,
        "service_pairs": len(d),
        "fee_cuts": len(cuts),
        "fee_rises": int((d["fee_step"] == "rise").sum()),
        "margin_up_after_cut": share("cut", "fx_up"),
        "margin_up_when_fee_same": share("same", "fx_up"),
        "margin_up_after_rise": share("rise", "fx_up"),
        "margin_down_after_cut": share("cut", "fx_down"),
        "margin_down_after_rise": share("rise", "fx_down"),
        "cut_and_up_median_fee_move": float(both["fee_move"].median()),
        "cut_and_up_median_margin_move": float(both["fx_move"].median()),
        "cut_and_up_total_cost_not_lower": 100 * float(((both["fee_move"] + both["fx_move"]) >= 0).mean()),
        "by_year": cuts.groupby("year")["fx_up"].agg(["mean", "count"]).reset_index().rename(columns={"mean": "share"}).to_dict("records"),
    }  # fmt: skip


def types_and_markets() -> dict:
    """Bank and digital gaps inside the same corridor and quarter, by year and sending market."""
    cells = """
        select s.corridor_key, c.focus_market, d.year, d.period_key,
            avg(total_cost_pct) filter (where comparison_group = 'Bank') - avg(total_cost_pct) filter (where comparison_group = 'Money transfer operator') as bank_gap,
            avg(total_cost_pct) filter (where digital_status = 'Digital') - avg(total_cost_pct) filter (where digital_status = 'Not digital') as digital_gap
        from fct_transfer_pricing s join dim_provider_type using (provider_type_key) join dim_service using (service_key)
        join dim_corridor c using (corridor_key) join dim_date d using (period_key)
        where is_comparable and amount_usd = 200 group by all"""
    years = query(f"""
        with cells as ({cells}), y as (select corridor_key, focus_market, year, avg(bank_gap) as bank_gap, avg(digital_gap) as digital_gap from cells group by all)
        select year, avg(bank_gap) as bank_gap, count(bank_gap) as bank_corridors, avg(digital_gap) as digital_gap, count(digital_gap) as digital_corridors
        from y group by year order by year""")
    steady = query(f"""
        with cells as ({cells}), y as (select corridor_key, year, avg(bank_gap) as g from cells where year in ({BASE_YEAR}, 2025) group by all),
        w as (select corridor_key, max(g) filter (where year = {BASE_YEAR}) as a, max(g) filter (where year = 2025) as b from y group by 1)
        select corridor_key, a, b from w where a is not null and b is not null order by 1""")
    # How far did the SAME services move? Year-on-year changes of matched services, added up
    chain = query(f"""
        with s as (
            select corridor_key, provider_key, service_key, comparison_group as kind, d.year, avg(total_cost_pct) as cost
            from fct_transfer_pricing f join dim_provider_type using (provider_type_key) join dim_date d using (period_key)
            where is_comparable and amount_usd = 200 and d.year >= {BASE_YEAR} group by all)
        select a.kind, b.year, avg(b.cost - a.cost) as step, count(*) as services
        from s a join s b using (corridor_key, provider_key, service_key, kind)
        where b.year = a.year + 1 and a.kind in ('Bank', 'Money transfer operator') group by all order by 1, 2""")
    markets = query("""
        select c.focus_market, d.year, avg(s.median_provider_cost_pct) as typical, avg(s.best_three_cost_pct) as best_three, avg(s.avg_fee_pct) as fee,
            avg(s.avg_fx_margin_pct) as fx, avg(s.provider_count) as providers, count(distinct s.corridor_key) as corridors
        from fct_corridor_summary s join dim_corridor c using (corridor_key) join dim_date d using (period_key)
        where s.amount_usd = 200 and s.is_rankable and d.year >= 2016 group by all order by 1, 2""")
    change = (steady["b"] - steady["a"]).to_numpy()
    outside_italy = steady[~steady["corridor_key"].str.startswith("ITA")]
    return {
        "by_year": years.to_dict("records"),
        "bank_gap_matched": {
            "corridors": len(steady), "before": float(steady["a"].mean()), "now": float(steady["b"].mean()),
            "change": float(change.mean()), "ci95": boot(change, np.mean),
            "without_italy": {"corridors": len(outside_italy), "before": float(outside_italy["a"].mean()), "now": float(outside_italy["b"].mean())},
        },
        "same_service_change_since_base": {
            kind: {"change": float(part["step"].sum()), "fewest_services_in_a_year": int(part["services"].min())}
            for kind, part in chain.groupby("kind")
        },
        "markets": markets.to_dict("records"),
    }  # fmt: skip


def without_nan(item):
    """JSON has no "not a number": a missing value is written as null."""
    if isinstance(item, dict):
        return {k: without_nan(v) for k, v in item.items()}
    if isinstance(item, list):
        return [without_nan(v) for v in item]
    return None if isinstance(item, float) and np.isnan(item) else item


def run() -> dict:
    result = {
        "minimum_corridors": MIN_CORRIDORS,
        "base_year": BASE_YEAR,
        "latest_gaps": latest_gaps(),
        "by_year": by_year(),
        "matched_change": matched_change(),
        "staying_cheap": staying_cheap(),
        "fee_cuts": fee_cuts(),
        "types_and_markets": types_and_markets(),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "provider_history.json").write_text(
        json.dumps(without_nan(result), indent=2, allow_nan=False), encoding="utf-8"
    )
    log.info("wrote provider_history.json")
    return result


if __name__ == "__main__":
    run()
