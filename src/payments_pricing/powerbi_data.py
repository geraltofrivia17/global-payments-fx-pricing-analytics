"""Export the marts Power BI reads, as Parquet, to powerbi/data/ (local only, not committed)."""

from __future__ import annotations

import json

import duckdb
import pandas as pd

from .config import POWERBI_DATA_DIR, RESULTS_DIR, WAREHOUSE, get_logger

log = get_logger("powerbi_data")

# Only columns the report uses. Hash keys become small integers, which compress far better.
QUERIES = {
    "period": "select period_key, period_label, year, quarter, quarter_start, period_index, recency from dim_date",
    "amount": "select amount_usd, amount_label from dim_transfer_amount",
    "corridor": """select corridor_key, corridor_name, sending_country, receiving_country, sending_region,
        receiving_region, focus_market, observed_quarters, is_active from dim_corridor""",
    "sending_country": """select country_key, country_name, region_short as region, income_group from dim_country
        where country_key in (select sending_iso3 from dim_corridor)""",
    "receiving_country": """select country_key, country_name, region_short as region, income_group,
        inflow_usd_million from dim_country where country_key in (select receiving_iso3 from dim_corridor)""",
    "provider": """select provider_key, provider_name, main_comparison_group as provider_group,
        is_digital_only_mto, corridors_latest from dim_provider""",
    "provider_type": "select row_number() over (order by provider_type) as provider_type_id, provider_type, comparison_group from dim_provider_type",
    "service": """select row_number() over (order by service_key) as service_id, payment_method, access_channel,
        receiving_method, speed, speed_order, digital_status from dim_service""",
    "prices": """select f.period_key, f.corridor_key, f.sending_iso3, f.receiving_iso3, f.provider_key,
        t.id as provider_type_id, s.id as service_id, f.amount_usd, round(f.fee_pct, 4) as fee_pct,
        f.fx_margin_pct, f.total_cost_pct, f.fx_status, f.is_headline, f.is_comparable, f.is_real_200
        from fct_transfer_pricing f
        join (select provider_type_key, row_number() over (order by provider_type) as id from dim_provider_type) t using (provider_type_key)
        join (select service_key, row_number() over (order by service_key) as id from dim_service) s using (service_key)""",
    "provider_market": """select f.period_key, f.corridor_key, c.sending_iso3, c.receiving_iso3, f.provider_key, f.amount_usd,
        f.provider_count, round(f.best_total_cost_pct, 4) as best_total_cost_pct, round(f.lowest_fee_pct, 4) as lowest_fee_pct,
        round(f.best_offer_fx_margin_pct, 4) as best_offer_fx_margin_pct, round(f.premium_to_median_pts, 4) as premium_to_median_pts,
        round(f.premium_to_lowest_pts, 4) as premium_to_lowest_pts, cast(f.rank_on_fee as integer) as rank_on_fee,
        cast(f.rank_on_total as integer) as rank_on_total, f.places_lost_after_fx, f.is_cheapest, f.is_top_three,
        f.has_conversion, round(f.rolling_8_stddev_pts, 4) as rolling_8_stddev_pts
        from fct_provider_performance f join dim_corridor c using (corridor_key)""",
    "corridor_quarter": """select f.period_key, f.corridor_key, c.sending_iso3, c.receiving_iso3, f.amount_usd, f.service_count,
        f.provider_count, round(f.avg_total_cost_pct, 4) as avg_total_cost_pct, round(f.avg_fee_pct, 4) as avg_fee_pct,
        round(f.avg_fx_margin_pct, 4) as avg_fx_margin_pct,
        round(f.median_provider_cost_pct, 4) as median_provider_cost_pct, round(f.best_three_cost_pct, 4) as best_three_cost_pct,
        round(f.customer_gap_pts, 4) as customer_gap_pts, round(f.iqr_total_cost_pts, 4) as iqr_total_cost_pts,
        round(f.moving_avg_4_pct, 4) as moving_avg_4_pct, f.is_rankable, round(f.amount_real_usd, 1) as amount_real_usd
        from fct_corridor_summary f join dim_corridor c using (corridor_key)""",
    "opportunity": """select o.corridor_key, c.sending_iso3, c.receiving_iso3, o.scenario, o.opportunity_score,
        cast(o.scenario_rank as integer) as scenario_rank, o.score_cost_level, o.score_persistence, o.score_customer_gap,
        o.score_low_competition, o.score_market_size, o.cost_level_pct, o.best_three_cost_pct, o.customer_gap_pts,
        o.provider_count, o.persistence_share, o.compliance_route, r.random_weight_top20_share, r.verdict, r.route, r.rank_on_cost_alone
        from fct_pricing_opportunity o join dim_corridor c using (corridor_key) join shortlist r using (corridor_key)""",
    "quality_check": "select period_key, replace(check_name, ' (margin below -5%)', '') as check_name, dimension, cast(rows_flagged as bigint) as rows_flagged, rows_tested from fct_data_quality",
    "published_check": """select case metric when 'international_mto_index' then 'Western Union and MoneyGram index'
        else upper(left(metric, 1)) || replace(substr(metric, 2), '_', ' ') end as metric, coalesce(c.country_name, p.segment) as segment, d.period_label, p.amount_usd,
        p.published_pct, round(p.rebuilt_pct, 4) as rebuilt_pct, p.difference_pts, p.status
        from rpt_published_reconciliation p join dim_date d using (period_key)
        left join dim_country c on p.segment = c.country_key""",
}  # fmt: skip


def evidence() -> dict[str, pd.DataFrame]:
    """Small tables from the tested analyses, so the report shows counts and not only conclusions."""
    read = lambda name: json.loads((RESULTS_DIR / f"{name}.json").read_text(encoding="utf-8"))  # noqa: E731
    test = pd.DataFrame(read("backtest")["yearly"])
    test["start_year"] = test["origin"].str[:4].astype(int)
    trend = read("regression")["same_service_trend"]
    path = [
        {"period_key": period, "basis": basis, "change_pts": round(value, 4)}
        for basis, key in (("All surveyed services", "plain_path"), ("Same services only", "path"))
        for period, value in zip(trend["periods"], trend["total"][key], strict=True)
    ]
    moves = pd.DataFrame(r for r in read("provider_history")["matched_change"] if "gap_now" in r)
    return {
        "backtest": test[["rule", "start_year", "held_back", "measured", "still_open"]],
        "same_service": pd.DataFrame(path),
        "provider_shift": moves[["provider", "matched", "gap_before", "gap_now", "price_change", "market_change"]].round(4),
    }  # fmt: skip


def run() -> dict[str, int]:
    POWERBI_DATA_DIR.mkdir(parents=True, exist_ok=True)
    shortlist = pd.read_csv(RESULTS_DIR / "opportunity_shortlist.csv")
    counts = {}
    with duckdb.connect(str(WAREHOUSE), read_only=True) as con:
        con.execute("set search_path = 'marts'")
        con.register("shortlist", shortlist)
        small = evidence()
        for name, frame in small.items():
            con.register(f"{name}_frame", frame)
        for name, sql in (QUERIES | {n: f"select * from {n}_frame" for n in small}).items():
            target = (POWERBI_DATA_DIR / f"{name}.parquet").as_posix()
            con.execute(f"copy ({sql}) to '{target}' (format parquet, compression zstd)")
            counts[name] = con.execute(f"select count(*) from '{target}'").fetchone()[0]
    log.info("exported %s tables, %s rows", len(counts), f"{sum(counts.values()):,}")
    return counts


if __name__ == "__main__":
    run()
