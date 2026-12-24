"""Build dashboard/index.html: one self-contained page from precomputed, aggregated results.

Only corridor and provider averages are embedded. Individual survey quotes stay out of the page.
"""

from __future__ import annotations

import json

import pandas as pd

from .config import HEADLINE_LABEL, RESULTS_DIR, ROOT, get_logger
from .stats import query

log = get_logger("dashboard")
FOLDER = ROOT / "dashboard"


def rows(sql: str) -> list[list]:
    frame = query(sql)
    for column in frame.select_dtypes("float"):
        # Five decimals, so the page's own rounding is the only rounding the reader sees
        frame[column] = frame[column].round(9).round(5)
    return json.loads(frame.to_json(orient="values"))


def collect() -> dict:
    shortlist = pd.read_csv(RESULTS_DIR / "opportunity_shortlist.csv")
    strategies = [
        "Evidence-led",
        "Customer affordability",
        "Competitive pricing",
        "Market expansion",
    ]
    shortlist = shortlist[shortlist[strategies].min(axis=1) <= 25]
    keep = ["corridor_name", *strategies, "random_weight_top20_share", "cost_level_pct", "best_three_cost_pct", "customer_gap_pts", "provider_count", "verdict", "needs_compliance_review", "route", "rank_on_cost_alone"]  # fmt: skip
    facts = json.loads((RESULTS_DIR / "facts.json").read_text(encoding="utf-8"))
    test = json.loads((RESULTS_DIR / "backtest.json").read_text(encoding="utf-8"))
    return {
        "period": HEADLINE_LABEL,
        "coverage_200": rows("""select count(*) from fct_corridor_summary join dim_date using (period_key)
            where is_headline_period and amount_usd = 200""")[0][0],
        "like_for_like": round(next(r["like_for_like_pct"] for r in facts["shrunken_amounts"] if r["receiving_region"] == "All regions"), 5),
        # rule -> share of its 20 corridors still open a year later, 2015 to 2024
        "track_record": {r["rule"]: round(r["hit_rate"], 5) for r in test["results"]["all"]},
        "periods": [r[0] for r in rows("select period_label from dim_date order by period_index")],
        # amount, segment type, segment, average, median, fee, fx, services
        "segments": rows("""select amount_usd, segment_type, segment, avg_total_cost_pct, median_total_cost_pct, avg_fee_pct,
            avg_fx_margin_pct, service_count from fct_market_trends join dim_date using (period_key)
            where is_headline_period and service_count >= 2 and segment_type <> 'Sending country' order by 1, 2, 4 desc"""),
        # amount, period index, average, median, fee, fx
        "trend": rows("""select amount_usd, period_index, avg_total_cost_pct, median_total_cost_pct, avg_fee_pct, avg_fx_margin_pct
            from fct_market_trends join dim_date using (period_key) where segment_type = 'Global' order by 1, 2"""),
        # key, from, to, amount, average, fee, fx, typical, best three, providers, services, rankable, real value
        "corridors": rows("""select corridor_key, sending_country, receiving_country, amount_usd, avg_total_cost_pct, avg_fee_pct,
            avg_fx_margin_pct, median_provider_cost_pct, best_three_cost_pct, provider_count, service_count, is_rankable, round(amount_real_usd)
            from fct_corridor_summary join dim_corridor using (corridor_key) join dim_date using (period_key)
            where is_headline_period and service_count >= 2 order by 2, 3, 4"""),
        # key -> [[period index, average, fee, fx], ...] at US$200
        "history": {
            key: group[["period_index", "a", "f", "x"]].to_numpy().tolist()
            for key, group in query("""select corridor_key, period_index, round(round(avg_total_cost_pct, 9), 2) as a, round(round(avg_fee_pct, 9), 2) as f,
                round(round(avg_fx_margin_pct, 9), 2) as x from fct_corridor_summary join dim_date using (period_key) join dim_corridor using (corridor_key)
                where amount_usd = 200 and is_active and service_count >= 2 order by 1, 2""").groupby("corridor_key")
        },
        # name, type, corridors, premium, cheapest share, top-three share, rank on fee, rank on total, volatility
        "providers": rows("""select provider_name, main_comparison_group, count(*) as n, median(premium_to_median_pts), 100 * avg(is_cheapest::int),
            100 * avg(is_top_three::int), avg(rank_on_fee), avg(rank_on_total), median(rolling_8_stddev_pts)
            from fct_provider_performance join dim_provider using (provider_key) join dim_date using (period_key)
            where is_headline_period and amount_usd = 200 group by 1, 2 having count(*) >= 10 order by 4"""),
        "strategies": strategies,
        "opportunities": json.loads(shortlist[keep].round(5).to_json(orient="values")),
    }  # fmt: skip


def run() -> int:
    data = json.dumps(collect(), ensure_ascii=False, separators=(",", ":"))
    page = (FOLDER / "template.html").read_text(encoding="utf-8").replace("/*DATA*/null", data)
    (FOLDER / "index.html").write_text(page, encoding="utf-8", newline="\n")
    log.info("wrote dashboard/index.html (%s KB)", len(page.encode()) // 1024)
    return len(page)


if __name__ == "__main__":
    run()
