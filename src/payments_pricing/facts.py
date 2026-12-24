"""Collect every number quoted in the documents into reports/results/facts.json.

Documents read this file and nothing else, so a rebuild cannot leave a stale figure in the text.
"""

from __future__ import annotations

import json

import pandas as pd

from .config import RESULTS_DIR, ROOT, get_logger
from .scenarios import Scenario, elasticity_needed, first_percent, volume_to_offset
from .stats import query

log = get_logger("facts")


def records(sql: str) -> list[dict]:
    return json.loads(query(sql).to_json(orient="records"))


def sql_file(name: str) -> list[dict]:
    return records((ROOT / "sql" / name).read_text(encoding="utf-8"))


def run() -> dict:
    statistics = json.loads((RESULTS_DIR / "statistics.json").read_text(encoding="utf-8"))
    sensitivity = json.loads(
        (RESULTS_DIR / "opportunity_sensitivity.json").read_text(encoding="utf-8")
    )
    shortlist = pd.read_csv(RESULTS_DIR / "opportunity_shortlist.csv")
    base = {
        "amount": 200,
        "processing_cost": 1.5,
        "variable_cost_pct": 0.5,
        "fixed_monthly_cost": 60000,
        "monthly_transfers": 30000,
    }
    current, proposed = (
        Scenario(fee=3, fx_margin_pct=2, **base),
        Scenario(fee=2, fx_margin_pct=1.5, **base),
    )

    facts = {
        "coverage": records("""
            select (select count(*) from fct_transfer_pricing) // 2 as source_rows,
                (select count(*) from fct_transfer_pricing) as price_rows,
                (select count(*) from fct_transfer_pricing where is_headline) as headline_rows,
                (select count(*) from dim_date) as quarters, (select count(*) from dim_corridor) as corridors_ever,
                (select count(*) from dim_provider) as providers_ever, count(distinct corridor_key) as corridors,
                count(distinct sending_iso3) as senders, count(distinct receiving_iso3) as receivers,
                count(distinct provider_key) as providers, count(*) as services
            from fct_transfer_pricing join dim_date using (period_key)
            where is_headline_period and is_headline and amount_usd = 200""")[0],
        "exclusions": records("select headline_status, count(*) as price_rows from fct_transfer_pricing group by 1 order by 2 desc"),
        "global": {
            str(r["amount_usd"]): r
            for r in records("""select amount_usd, avg_total_cost_pct as average, median_total_cost_pct as median, avg_fee_pct as fee,
                avg_fx_margin_pct as fx, 100 * avg_fx_margin_pct / avg_total_cost_pct as fx_share, change_since_start_pts as since_2011
                from fct_market_trends join dim_date using (period_key) where is_headline_period and segment_type = 'Global'""")
        },
        "fx_share_2011": records("""select 100 * avg_fx_margin_pct / avg_total_cost_pct as v from fct_market_trends
            where period_key = '2011_1Q' and segment_type = 'Global' and amount_usd = 200""")[0]["v"],
        "trend": records("""select period_label, quarter_start, avg_total_cost_pct as average, median_total_cost_pct as median, avg_fee_pct as fee, avg_fx_margin_pct as fx
            from fct_market_trends join dim_date using (period_key) where segment_type = 'Global' and amount_usd = 200 order by period_index"""),
        "provider_types": records("""select segment, avg_total_cost_pct as average, avg_fee_pct as fee, avg_fx_margin_pct as fx, service_count as n
            from fct_market_trends join dim_date using (period_key) where is_headline_period and segment_type = 'Provider type' and amount_usd = 200 order by 2 desc"""),
        "focus_markets": records("""select focus_market, count(*) as corridors, avg(avg_total_cost_pct) as average, avg(avg_fee_pct) as fee, avg(avg_fx_margin_pct) as fx,
                avg(customer_gap_pts) as gap, avg(provider_count) as providers
            from fct_corridor_summary join dim_corridor using (corridor_key) join dim_date using (period_key)
            where is_headline_period and amount_usd = 200 group by 1 order by 1"""),
        "focus_trend": records("""select period_label, quarter_start, focus_market, avg(avg_total_cost_pct) as average, count(*) as corridors
            from fct_corridor_summary join dim_corridor using (corridor_key) join dim_date using (period_key)
            where amount_usd = 200 and year >= 2016 group by all order by 2, 3"""),
        "providers": records("""select provider_name, count(*) as corridors, median(premium_to_median_pts) as premium, avg(rank_on_fee) as rank_on_fee,
                avg(rank_on_total) as rank_on_total, 100 * avg(is_cheapest::int) as cheapest, 100 * avg(is_top_three::int) as top_three, median(rolling_8_stddev_pts) as volatility
            from fct_provider_performance join dim_provider using (provider_key) join dim_date using (period_key)
            where is_headline_period and amount_usd = 200 group by 1 having count(*) >= 20 order by 3"""),
        "ranked_corridors": sql_file("01_most_expensive_and_cheapest_corridors.sql"),
        "cheap_fee_wide_margin": sql_file("03_cheap_fee_expensive_rate.sql"),
        "fee_only": {str(r["amount_usd"]): r for r in sql_file("04_cost_of_comparing_on_fees_only.sql")},
        "africa_without_south_africa_pct": records("""select avg(f.total_cost_pct) as v from fct_transfer_pricing f join dim_corridor c using (corridor_key)
            join dim_date using (period_key) where is_headline_period and f.amount_usd = 200 and f.is_headline
            and c.receiving_region = 'Sub-Saharan Africa' and f.sending_iso3 <> 'ZAF'""")[0]["v"],
        "fee_only_when_misled": records("""with m as (
                select first(best_total_cost_pct order by round(lowest_fee_pct, 9), best_total_cost_pct) as picked, min(best_total_cost_pct) as lowest
                from fct_provider_performance join dim_date using (period_key)
                where is_headline_period and amount_usd = 200 group by corridor_key having count(*) >= 4)
            select avg(picked - lowest) as extra_pts, 2 * avg(picked - lowest) as extra_usd from m where picked > lowest + 0.005""")[0],
        "uk_fx_check": records("""select avg(avg_fx_margin_pct) as fx, median(avg_fx_margin_pct) as median_fx, median(avg_fee_pct) as median_fee,
            sum((avg_fx_margin_pct > avg_fee_pct)::int) as corridors_fx_above_fee, count(*) as corridors
            from fct_corridor_summary join dim_corridor using (corridor_key) join dim_date using (period_key)
            where is_headline_period and amount_usd = 200 and focus_market = 'United Kingdom'""")[0],
        "scored_benchmark": {
            str(r["amount_usd"]): r["v"]
            for r in records("""select amount_usd, avg(typical) as v from (
                    select amount_usd, corridor_key, avg(median_provider_cost_pct) as typical
                    from fct_corridor_summary join dim_date using (period_key)
                    where period_index > (select max(period_index) - 4 from dim_date)
                        and corridor_key in (select corridor_key from fct_pricing_opportunity)
                    group by all) group by 1""")
        },
        "china_history": records("""select period_label, median_provider_cost_pct as typical, best_three_cost_pct as best_three,
                (select median(o.median_provider_cost_pct) from fct_corridor_summary o where o.period_key = f.period_key and o.amount_usd = 200
                    and o.corridor_key in (select corridor_key from fct_pricing_opportunity)) as middle
            from fct_corridor_summary f join dim_date using (period_key) where corridor_key = 'DEU-CHN' and amount_usd = 200
                and period_index > (select max(period_index) - 12 from dim_date) order by period_index"""),
        "persistence": sql_file("05_persistence_of_expensive_corridors.sql"),
        "shrunken_amounts": sql_file("09_effect_of_shrunken_survey_amounts.sql"),
        "uk_germany_gaps": sql_file("10_uk_and_german_savings_gap.sql"),
        "quality": records("""select check_name, dimension, sum(rows_flagged) as flagged, sum(rows_tested) as tested,
            sum(rows_flagged) filter (where period_key = (select period_key from dim_date where is_headline_period)) as flagged_latest from fct_data_quality group by 1, 2 order by 3 desc"""),
        "published": records("select status, count(*) as n from rpt_published_reconciliation group by 1"),
        "published_differences": records("select metric, segment, published_pct, round(rebuilt_pct, 2) as rebuilt_pct from rpt_published_reconciliation where status <> 'Matches'"),
        "statistics": statistics,
        "opportunity": sensitivity,
        **{name: json.loads((RESULTS_DIR / f"{name}.json").read_text(encoding="utf-8")) for name in ("backtest", "regression", "provider_history", "affordability")},
        "shortlist": json.loads(shortlist[shortlist["verdict"] == "Consistently high"].to_json(orient="records")),
        "majority_only": json.loads(shortlist[(shortlist["random_weight_top20_share"] > 0.5) & (shortlist["verdict"] != "Consistently high")].to_json(orient="records")),
        "uk_shortlist": json.loads(shortlist[shortlist["focus_market"] == "United Kingdom"].head(4).to_json(orient="records")),
        "scenario": {
            "current_price_pct": current.customer_cost_pct, "proposed_price_pct": proposed.customer_cost_pct,
            "current_contribution": current.contribution_per_transfer, "proposed_contribution": proposed.contribution_per_transfer,
            "current_operating": current.operating_contribution, "proposed_operating": proposed.operating_contribution,
            "extra_volume_needed": volume_to_offset(current, proposed), "elasticity_needed": elasticity_needed(current, proposed), "saving_per_transfer": current.customer_cost - proposed.customer_cost,
            "proposed_break_even": proposed.break_even_transfers,
            "price_change": proposed.customer_cost / current.customer_cost - 1,
            "first_percent_needs": first_percent(current),
            "transfers_now": current.monthly_transfers, "transfers_needed": current.monthly_transfers * (1 + volume_to_offset(current, proposed)),
        },
    }  # fmt: skip
    (RESULTS_DIR / "facts.json").write_text(
        json.dumps(facts, indent=1, ensure_ascii=False), encoding="utf-8"
    )
    log.info("wrote facts.json")
    return facts


if __name__ == "__main__":
    run()
