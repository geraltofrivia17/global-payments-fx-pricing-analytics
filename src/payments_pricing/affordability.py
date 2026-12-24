"""Transfer cost by the income group of the receiving country. Writes reports/results/affordability.json.

The World Bank's country classification puts cost in context without pretending to know anyone's
income. National income per person is deliberately not used: see docs/affordability.md.
"""

from __future__ import annotations

import json

import pandas as pd

from .config import RESULTS_DIR, get_logger
from .stats import cluster_bootstrap_mean, clustered_ols, query, within

log = get_logger("affordability")
ORDER = ["Low income", "Lower middle income", "Upper middle income", "High income"]


def run() -> dict:
    d = query("""
        select s.corridor_key, c.sending_iso3, k.income_group, s.is_rankable, s.avg_total_cost_pct as average, s.median_provider_cost_pct as typical,
            s.best_three_cost_pct as best_three, s.provider_count
        from fct_corridor_summary s join dim_corridor c using (corridor_key) join dim_country k on k.country_key = c.receiving_iso3
        join dim_date d using (period_key) where d.is_headline_period and s.amount_usd = 200 order by 1""")
    rows = []
    for group in ORDER:
        everyone = d[d["income_group"] == group]
        part = everyone[everyone["is_rankable"]]
        if len(part) < 5:
            rows.append(
                {"income_group": group, "corridors": len(everyone), "comparable": len(part)}
            )
            continue
        rows.append(
            {
                "income_group": group,
                "corridors": len(everyone),
                "comparable": len(part),
                "average_published_basis": float(everyone["average"].mean()),
                "average": float(part["average"].mean()),
                "average_ci95": cluster_bootstrap_mean(part, "average", "corridor_key"),
                "typical_provider": float(part["typical"].mean()),
                "three_cheapest": float(part["best_three"].mean()),
                "share_of_corridors_above_5pct": 100 * float((part["average"] > 5).mean()),
                "share_where_three_cheapest_below_3pct": 100 * float((part["best_three"] < 3).mean()),
                "providers": float(part["provider_count"].mean()),
            }
        )  # fmt: skip
    # Within one sending country, do poorer destinations cost more?
    fair = d[d["is_rankable"] & d["income_group"].isin(ORDER)].reset_index(drop=True)
    flags = pd.DataFrame({g: (fair["income_group"] == g).astype(float) for g in ORDER[:1] + ORDER[2:]})  # fmt: skip
    flat = within(pd.concat([fair, flags], axis=1), ["average", *flags], ["sending_iso3"])
    result = {
        "by_income_group": rows,
        "same_sender_against_lower_middle": clustered_ols(
            flat["average"], flat[list(flags)], fair["sending_iso3"], fair["sending_iso3"].nunique()
        ),
        "corridors_above_5pct": int((d["average"] > 5).sum()),
        "corridors": len(d),
        "comparable_above_5pct": int((fair["average"] > 5).sum()),
        "comparable": len(fair),
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "affordability.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    log.info("wrote affordability.json")
    return result


if __name__ == "__main__":
    run()
