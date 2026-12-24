"""Pricing scenario arithmetic, used by the tests, the Excel reconciliation and the web demo checks.

Costs, volumes and prices passed in are illustrative assumptions. Contribution here is price
charged minus assumed variable cost. It is not any provider's profit.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

NOTHING = 1e-9  # US$: anything smaller is rounding error in the subtraction, not a contribution


class InvalidInput(ValueError):
    """An input that would make the model meaningless."""


@dataclass(frozen=True)
class Scenario:
    amount: float
    monthly_transfers: float
    fee: float
    fx_margin_pct: float
    processing_cost: float
    variable_cost_pct: float
    fixed_monthly_cost: float
    new_customers: float = 0.0
    acquisition_cost: float = 0.0

    def __post_init__(self) -> None:
        for name, value in vars(self).items():
            if value is None or not math.isfinite(value):
                raise InvalidInput(f"{name} is missing or not a number")
        if self.amount <= 0:
            raise InvalidInput("Transfer amount must be above zero")
        for name in (
            "monthly_transfers", "fee", "processing_cost", "variable_cost_pct",
            "fixed_monthly_cost", "new_customers", "acquisition_cost",
        ):  # fmt: skip
            if getattr(self, name) < 0:
                raise InvalidInput(f"{name} cannot be negative")
        if self.fee > self.amount:
            raise InvalidInput("Fee cannot exceed the transfer amount")
        if not -5 <= self.fx_margin_pct <= 25:
            raise InvalidInput("FX margin must be between -5% and 25%")

    @property
    def customer_cost(self) -> float:
        """Fee plus the value of the FX margin, in the sending currency."""
        return self.fee + self.amount * self.fx_margin_pct / 100

    @property
    def customer_cost_pct(self) -> float:
        return 100 * self.customer_cost / self.amount

    @property
    def variable_cost(self) -> float:
        return self.processing_cost + self.amount * self.variable_cost_pct / 100

    @property
    def contribution_per_transfer(self) -> float:
        # What the customer pays is the illustrative gross pricing revenue
        return self.customer_cost - self.variable_cost

    @property
    def monthly_revenue(self) -> float:
        return self.customer_cost * self.monthly_transfers

    @property
    def monthly_contribution(self) -> float:
        return self.contribution_per_transfer * self.monthly_transfers

    @property
    def operating_contribution(self) -> float:
        return (
            self.monthly_contribution
            - self.fixed_monthly_cost
            - self.new_customers * self.acquisition_cost
        )

    @property
    def break_even_transfers(self) -> float | None:
        """Monthly transfers that cover fixed and acquisition cost; None if a transfer earns nothing."""
        if self.contribution_per_transfer <= NOTHING:
            return None
        return (
            self.fixed_monthly_cost + self.new_customers * self.acquisition_cost
        ) / self.contribution_per_transfer


def volume_to_offset(current: Scenario, proposed: Scenario) -> float | None:
    """Extra volume (as a fraction) needed for the new price to earn the current contribution.

    This is the hurdle a price cut must clear. It does not predict that volume will respond.
    """
    if proposed.contribution_per_transfer <= NOTHING or current.monthly_contribution <= NOTHING:
        return None
    needed = current.monthly_contribution / proposed.contribution_per_transfer
    return needed / current.monthly_transfers - 1


def first_percent(current: Scenario) -> float | None:
    """Extra volume (as a fraction) that a price 1% below today's would need to earn the same.

    The hurdle per 1% rises as the price falls, because each cut takes a larger share of what is left.
    """
    cut = 0.01 * current.customer_cost
    if cut <= 0 or current.contribution_per_transfer - cut <= NOTHING:
        return None
    return current.contribution_per_transfer / (current.contribution_per_transfer - cut) - 1


def respond(current: Scenario, proposed: Scenario, elasticity: float) -> Scenario:
    """The proposed price with volume moved by an ASSUMED constant elasticity.

    Nothing in a price survey can estimate this number: it holds no volumes. It is a what-if input.
    """
    if current.customer_cost <= 0 or proposed.customer_cost <= 0:
        raise InvalidInput("An elasticity needs both prices above zero")
    change = (proposed.customer_cost / current.customer_cost) ** elasticity
    return replace(proposed, monthly_transfers=current.monthly_transfers * change)


def elasticity_needed(current: Scenario, proposed: Scenario) -> float | None:
    """The constant elasticity at which the proposal earns today's operating contribution.

    ln(volume ratio) / ln(price ratio): a required value over the whole change, not an estimate of
    how customers behave, and not the two finite percentage changes divided by each other.

    None when the price does not change, when no volume would be enough, or when there is no price or
    volume today to change from.
    """
    if current.customer_cost <= 0 or current.monthly_transfers <= 0:
        return None
    ratio = proposed.customer_cost / current.customer_cost
    if ratio <= 0 or math.isclose(ratio, 1) or proposed.contribution_per_transfer <= NOTHING:
        return None
    fixed = proposed.fixed_monthly_cost + proposed.new_customers * proposed.acquisition_cost
    volume = (current.operating_contribution + fixed) / proposed.contribution_per_transfer
    if volume <= 0:
        return None
    return math.log(volume / current.monthly_transfers) / math.log(ratio)
