"""No future information in past rankings, checked by changing the future."""

import numpy as np
import pandas as pd
import pytest

from payments_pricing import backtest


@pytest.fixture
def data():
    rng = np.random.default_rng(1)
    rows = []
    for c in range(60):
        level = rng.uniform(2, 15)
        for t in range(1, 31):
            cost = level + rng.normal(0, 0.5)
            gap = cost * rng.uniform(0.2, 0.6)
            rows.append(
                dict(corridor_key=f"AAA-{c:03d}", corridor_name=f"A to {c}", sending_iso3="AAA", receiving_iso3=f"{c:03d}", period_index=t,
                     period_key=f"{2011 + (t - 1) // 4}_{(t - 1) % 4 + 1}Q", year=2011 + (t - 1) // 4, cost=cost, best_three=cost - gap, gap=gap,
                     providers=float(rng.integers(5, 12)), spread=rng.uniform(1, 5), fee=cost / 2, fx=cost / 2, total=cost, distorted=0.0,
                     above_median=int(cost > 8), sending_currency="USD", amount_lcu=200.0)
            )  # fmt: skip
    years = range(2007, 2019)
    return {
        "summary": pd.DataFrame(rows),
        "rates": pd.DataFrame({"iso3": "AAA", "year": list(years), "lcu_per_usd": 1.0}),
        "inflows": pd.DataFrame([{"receiving_iso3": f"{c:03d}", "year": y, "inflow": 100.0 + c} for c in range(60) for y in years]),
        "weights": pd.DataFrame([[0.2, 0.4, 0.2, 0.1, 0.1]], index=["Evidence-led"], columns=backtest.FACTORS),
    }  # fmt: skip


def test_changing_the_future_does_not_change_a_past_ranking(data):
    start = 18
    before = backtest.rules(backtest.snapshot(data, start), data["weights"])
    later = data["summary"]["period_index"] > start
    data["summary"].loc[later, ["cost", "gap", "providers", "spread"]] *= 7
    year = int(data["summary"].loc[data["summary"]["period_index"] == start, "year"].iloc[0])
    data["inflows"].loc[data["inflows"]["year"] >= year - 1, "inflow"] *= 100
    data["rates"].loc[data["rates"]["year"] >= year, "lcu_per_usd"] = 50.0
    after = backtest.rules(backtest.snapshot(data, start), data["weights"])
    pd.testing.assert_frame_equal(before, after)


def test_corridors_that_leave_are_counted_not_forgotten(data):
    start = 18
    universe = backtest.snapshot(data, start).index
    gone = (data["summary"]["corridor_key"] == "AAA-007") & (data["summary"]["period_index"] > start)  # fmt: skip
    data["summary"] = data["summary"][~gone]
    result = backtest.outcome(data, universe, start + 4)
    assert len(result) == len(universe)
    assert result.loc["AAA-007", "status"] == "Left the survey"
    assert np.isnan(result.loc["AAA-007", "opening"])


def test_ties_are_settled_by_name():
    scores = pd.Series(1.0, index=pd.Index([f"X{i:02d}" for i in range(30)][::-1], name="corridor_key"))  # fmt: skip
    assert list(backtest.top(scores)) == [f"X{i:02d}" for i in range(20)]
