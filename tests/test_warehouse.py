"""Behaviour checks on the models, run against the synthetic fixture."""

import re

import duckdb

from payments_pricing.config import ROOT


def one(con, sql):
    return con.execute(sql).fetchone()[0]


def test_provider_spellings_merge(warehouse):
    assert (
        one(warehouse, "select count(*) from dim_provider where provider_name ilike 'alpha%'") == 1
    )


def test_russia_and_undisclosed_rates_leave_the_headline(warehouse):
    sql = "select count(*) from fct_transfer_pricing where is_headline and (sending_iso3 = 'RUS' or fx_status = 'Not disclosed')"
    assert one(warehouse, sql) == 0


def test_shrunken_amount_is_flagged(warehouse):
    sql = (
        "select bool_or(is_amount_comparable) from fct_transfer_pricing where sending_iso3 = 'TUR'"
    )
    assert one(warehouse, sql) is False


def test_ranks_start_at_one_in_every_market(warehouse):
    sql = """select count(*) from (
        select min(rank_on_total) as best, min(rank_on_fee) as fee from fct_provider_performance
        group by period_key, corridor_key, amount_usd) where best <> 1 or fee <> 1"""
    assert one(warehouse, sql) == 0


def test_digital_status_is_unknown_before_2016q2(warehouse):
    sql = """select count(*) from fct_transfer_pricing join dim_service using (service_key)
        where period_key < '2016_2Q' and digital_status <> 'Not recorded'"""
    assert one(warehouse, sql) == 0


def test_change_compares_with_previous_observed_quarter(warehouse):
    sql = """
        with s as (
            select *, lag(avg_total_cost_pct) over (
                partition by segment_type, segment, amount_usd order by period_key) as previous
            from fct_market_trends)
        select max(abs(change_pts - (avg_total_cost_pct - previous))) from s"""
    assert one(warehouse, sql) < 1e-9


def test_dollar_quotes_are_not_called_mislabelled():
    """US$200 quoted in dollars is right. Only 200 units of a local currency can be a wrong label."""
    sql = (ROOT / "dbt" / "models" / "intermediate" / "int_transfer_quotes.sql").read_text("utf-8")
    rule = re.search(r"coalesce\((a\.amount_lcu = a\.amount_usd.*?), false\)", sql, re.S).group(1)
    rows = "(values ('USD', 200, 500.0), ('CRC', 200, 500.0), ('CRC', 100000, 500.0), ('EUR', 200, 0.9))"
    flagged = duckdb.sql(
        f"select a.sending_currency, {rule} from (select *, 200 as amount_usd from {rows} as v(sending_currency, amount_lcu, rate)) as a, lateral (select a.rate as lcu_per_usd) as r order by amount_lcu, 1"
    ).fetchall()
    assert [f for _, f in flagged] == [True, False, False, False]
