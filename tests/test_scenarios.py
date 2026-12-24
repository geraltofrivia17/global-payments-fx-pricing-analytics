import math

import pytest

from payments_pricing.scenarios import (
    InvalidInput,
    Scenario,
    elasticity_needed,
    first_percent,
    respond,
    volume_to_offset,
)

BASE = {"amount": 200, "monthly_transfers": 30000, "fee": 3, "fx_margin_pct": 2, "processing_cost": 1.5, "variable_cost_pct": 0.5, "fixed_monthly_cost": 60000}  # fmt: skip


def test_worked_example():
    s = Scenario(**BASE)
    assert s.customer_cost == pytest.approx(7.0)  # 3 + 200 x 2%
    assert s.customer_cost_pct == pytest.approx(3.5)
    assert s.contribution_per_transfer == pytest.approx(4.5)  # 7 - 1.5 - 200 x 0.5%
    assert s.operating_contribution == pytest.approx(75000)
    assert s.break_even_transfers == pytest.approx(60000 / 4.5)


def test_price_cut_needs_more_volume():
    proposed = Scenario(**BASE | {"fee": 2, "fx_margin_pct": 1.5})
    # Contribution falls from 4.50 to 2.50, so volume must rise by 4.5 / 2.5 - 1
    assert volume_to_offset(Scenario(**BASE), proposed) == pytest.approx(0.8)


def test_no_break_even_when_every_transfer_loses_money():
    s = Scenario(**BASE | {"fee": 0, "fx_margin_pct": 0.5})
    assert s.break_even_transfers is None
    assert volume_to_offset(Scenario(**BASE), s) is None


@pytest.mark.parametrize("bad", [{"amount": 0}, {"fee": -1}, {"fee": 201}, {"fx_margin_pct": 60}, {"monthly_transfers": -5}, {"fee": math.nan}, {"fixed_monthly_cost": math.inf}, {"processing_cost": None}])  # fmt: skip
def test_invalid_inputs_are_refused(bad):
    with pytest.raises(InvalidInput):
        Scenario(**BASE | bad)


def test_elasticity_needed_makes_the_proposal_earn_the_same():
    today, proposed = Scenario(**BASE), Scenario(**BASE | {"fee": 2, "fx_margin_pct": 1.5})
    needed = elasticity_needed(today, proposed)
    assert needed == pytest.approx(math.log(1.8) / math.log(5 / 7))
    assert respond(today, proposed, needed).operating_contribution == pytest.approx(today.operating_contribution)  # fmt: skip


def test_zero_elasticity_means_no_change_in_volume():
    today, proposed = Scenario(**BASE), Scenario(**BASE | {"fee": 2})
    assert respond(today, proposed, 0).monthly_transfers == today.monthly_transfers


def test_no_elasticity_rescues_a_price_below_cost():
    assert elasticity_needed(Scenario(**BASE), Scenario(**BASE | {"fee": 0, "fx_margin_pct": 1})) is None  # fmt: skip


def test_the_hurdle_per_one_percent_is_not_the_elasticity():
    """A finite 1% cut, the whole cut and a constant elasticity are three different numbers."""
    today = Scenario(**BASE | {"fee": 3, "fx_margin_pct": 2})
    proposed = Scenario(**BASE | {"fee": 2, "fx_margin_pct": 1.5})
    assert volume_to_offset(today, proposed) == pytest.approx(0.80)
    assert first_percent(today) == pytest.approx(0.07 / 4.43)
    assert elasticity_needed(today, proposed) == pytest.approx(math.log(1.8) / math.log(5 / 7))


def test_edges_give_no_answer_instead_of_a_wrong_one():
    today = Scenario(**BASE)
    level = Scenario(**BASE | {"fee": 2.5, "fx_margin_pct": 0})  # price equals variable cost
    free = Scenario(**BASE | {"fee": 0, "fx_margin_pct": 0})
    idle = Scenario(**BASE | {"monthly_transfers": 0})
    assert level.contribution_per_transfer == 0 and level.break_even_transfers is None
    assert volume_to_offset(today, level) is None and elasticity_needed(today, level) is None
    assert free.operating_contribution == -135000 and free.break_even_transfers is None
    assert elasticity_needed(free, today) is None and first_percent(free) is None
    assert idle.operating_contribution == -60000 and volume_to_offset(idle, today) is None
    assert elasticity_needed(idle, level) is None
    with pytest.raises(InvalidInput):
        respond(today, free, -1.5)


def test_break_even_is_not_pushed_up_by_rounding_error():
    s = Scenario(**BASE | {"fee": 0.1, "fx_margin_pct": 1.45, "processing_cost": 0.2, "variable_cost_pct": 0.4})  # fmt: skip
    assert s.contribution_per_transfer == pytest.approx(2.0)
    assert math.ceil(round(s.break_even_transfers, 6)) == 30000
