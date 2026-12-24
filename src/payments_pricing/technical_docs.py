"""Write docs/backtest.md, regression.md, provider_history.md and affordability.md from the results."""

from __future__ import annotations

import json

from .config import RESULTS_DIR, get_logger
from .reference import table, write
from .regression import FEATURES, OUTCOMES

log = get_logger("technical_docs")


def saved(name: str) -> dict:
    return json.loads((RESULTS_DIR / f"{name}.json").read_text(encoding="utf-8"))


def span(values, decimals: int = 1) -> str:
    return f"{values[0]:.{decimals}f} to {values[1]:.{decimals}f}".replace("-", "−")


def signed(value: float, decimals: int = 1) -> str:
    text = f"{value:+.{decimals}f}"
    return (text if float(text) else text[1:]).replace("-", "−")


def backtest_doc() -> None:
    b = saved("backtest")
    part = {k: {r["rule"]: r for r in v} for k, v in b["results"].items()}
    every, late = part["all"], part["holdout"]
    score, cost, chance = every["Evidence-led"], every["Cost alone"], every["Chance"]
    gap = b["headline_minus_others"]["Cost alone"]
    close = next(r for r in b["against_cost_alone"] if r["rule"] == "Customer affordability")
    pct = lambda v: f"{100 * v:.0f}%"  # noqa: E731
    fine = lambda v: f"{100 * v:.1f}%"  # noqa: E731
    both = lambda v: f"{100 * v['difference']:.1f} points ({span([100 * x for x in v['ci95']])})"  # noqa: E731
    afford, latest = every["Customer affordability"], every["Latest survey's cost"]
    rows = [
        [r["rule"], f"{r['picks_open']} of {r['picks_measured']}" if "picks" in r else f"{r['picks_measured']:,} measured", fine(r["hit_rate"]), fine(part["development"][r["rule"]]["hit_rate"]), fine(late[r["rule"]]["hit_rate"]),
         f"{fine(r['hit_rate_if_missing_failed'])} to {fine(r['hit_rate_if_missing_succeeded'])}" if "picks" in r else "",
         fine(r["hit_rate_two_years"]) if "picks" in r else "", f"{r['rank_correlation']:.2f}" if "picks" in r else ""]
        for r in b["results"]["all"]
    ]  # fmt: skip
    labels = {"cost": "Typical provider's cost", "best_three": "Three cheapest", "gap": "Gap between them", "fee": "Fee", "fx": "FX margin", "spread": "Price spread", "providers": "Providers observed"}  # fmt: skip
    moves = [
        [labels[c["measure"]], f"{c['start_picked']:.1f}", f"{c['start_others']:.1f}", signed(c["change_picked"], 2), signed(c["change_others"], 2), span(c["difference_ci95"], 2)]
        for c in b["changes_over_the_year"]
    ]  # fmt: skip
    left = b["attrition"]
    total = sum(left.values())
    text = f"""# Backtest of the opportunity score

Rules were fixed first, in [backtest_protocol.md](backtest_protocol.md), and committed before any result was calculated. Code: `src/payments_pricing/backtest.py`. The whole test is repeated as one SQL query in `sql/11_backtest_of_the_opportunity_score.sql`, and the two agree.

## Answer

**The score finds corridors that stay open, but ranking on cost alone does it better.**

A corridor counts as still open when, four surveys later, it is still in the most expensive quarter of corridors and its gap to the three cheapest providers is at or above the middle corridor's. Of the corridors the evidence-led score picked, {pct(score["hit_rate"])} were still open, against {pct(chance["hit_rate"])} for a corridor taken at random. Ranking on cost alone reached {pct(cost["hit_rate"])}. The difference is {signed(100 * gap["difference"])} points (95% interval {span([100 * v for v in gap["ci95"]])}), and cost alone also leads in the holdout years. By the rule set in advance, the score **did not show any advantage over cost alone**.

## What this changes

- Cost should do the screening. The other factors are commercial preferences. They do not make the list better at predicting where prices stay high.
- Two factors are not about price, and they pull the score down on this test. Corridors picked for few providers ({pct(every["Fewest providers alone"]["hit_rate"])}) or for a large receiving market ({pct(every["Market size alone"]["hit_rate"])}) were open *less* often than chance. They may still matter to a business, because a larger market is worth more. That is a choice, not evidence.
- The shortlist now shows each corridor's rank on cost alone. Germany to China passes both tests.
- The weights were not changed after seeing this result. Tuning them to the past would only make the past look better.

## Why cost alone is the default, although customer affordability scored higher

The customer affordability strategy had {afford["picks_open"]} of {afford["picks_measured"]} measured picks still open ({fine(afford["hit_rate"])}). Cost alone had {cost["picks_open"]} of {cost["picks_measured"]} ({fine(cost["hit_rate"])}). Charts show whole percentages. Before rounding, the gap is {100 * close["difference"]:.1f} points. It is not statistically clear: the 95% interval runs from {span([100 * v for v in close["ci95"]])} points, and the two lists share {close["picks_in_common"]} of 200 picks. Affordability gives 40% of its weight to cost and 50% to persistence and the customer gap, so it is close to a cost ranking already.

Cost alone is recommended for three reasons.

1. **It was the benchmark named before the test.** Switching to whichever rule came out on top afterwards would be picking a winner by chance.
2. **It ranks on one observed price and needs no weights.** Nobody has to defend a 25% weight.
3. **No clear performance is given up.**

**Picks that could not be measured.** Each rule made 200 picks, 20 in each of ten years. A year later {200 - afford["picks_measured"]} affordability picks and {200 - cost["picks_measured"]} cost-alone picks could not be measured, because the survey amount had shrunk, fewer than four providers were seen or the rate was distorted. They are left out of the main rates, as the protocol says. The protocol also asks for two extremes:

| Unmeasured picks counted as | Affordability | Cost alone | Gap and 95% interval |
| --- | --- | --- | --- |
| Left out (main result) | {fine(afford["hit_rate"])} | {fine(cost["hit_rate"])} | {both(close)} |
| Closed | {fine(afford["hit_rate_if_missing_failed"])} | {fine(cost["hit_rate_if_missing_failed"])} | {both(close["if_missing_failed"])} |
| Open | {fine(afford["hit_rate_if_missing_succeeded"])} | {fine(cost["hit_rate_if_missing_succeeded"])} | {both(close["if_missing_succeeded"])} |

Zero is inside all three intervals. They come from resampling whole corridors with all their years 5,000 times. A separate cluster-robust formula gives nearly the same main interval, and `payments-pricing reconcile` checks that it does.

**The highest of all eleven rules** is cost in the latest survey alone: {latest["picks_open"]} of {latest["picks_measured"]} ({fine(latest["hit_rate"])}). Its lead over cost alone is {both(next(r for r in b["against_cost_alone"] if r["rule"] == "Latest survey's cost"))}, so it is not clear either. Any of the three is a reasonable first screen.

## All rules

Share of picked corridors still open a year later. Ten starting points, 20 picks each.

{table(["Rule", "Still open, of those measured", "All years", "2015 to 2021", "Holdout 2022 to 2024", "If unmeasured corridors all failed or all succeeded", "Two years later", "Rank correlation with later cost"], rows)}

## Year by year

{table(["Starting survey", "Period", "Corridors eligible", "Chance", "Evidence-led", "Cost alone", "Picks in common"], [[o["origin"].replace("_2Q", " Q2"), o["period"].capitalize(), o["eligible"], pct(o["chance"]), pct(o["headline"]), pct(o["rival"]), f"{o['distinct_picks_shared']} of 20"] for o in b["starting_points"]])}

## What happened to picked corridors over the following year

Percentage points, except providers. Picked by the evidence-led score against all other eligible corridors.

{table(["Measure", "Start, picked", "Start, others", "Change, picked", "Change, others", "95% interval for the difference"], moves)}

Only the gap changed clearly more than elsewhere: it narrowed. Part of that is expected, because corridors chosen for an extreme figure tend to look less extreme later.

## A correction made after the first results

On 18 December 2026 a second calculation, written without the warehouse, found one corridor missing from the starting lists of 2015 to 2021. Costa Rica to Nicaragua is quoted in US dollars, and a data check had read "200 US dollars" as a mislabelled local amount. The protocol includes it, so it was put back. No weight, factor or rule was changed.

One pick changed: affordability went from 154 to {afford["picks_open"]} of {afford["picks_measured"]} open, and its lead over cost alone from 1.2 to {100 * close["difference"]:.1f} points. Every other rule, the decision and the recommendation stayed the same. That one borderline corridor can move the lead this much is another sign that it is not a real difference.

## How the test avoids seeing the future

- Each ranking uses surveys up to its own starting quarter. A software test multiplies every later price by seven and checks that the ranking does not move.
- The value of the survey amount uses the previous year's exchange rate. Market size uses remittances two to four years old.
- Sanctions and FATF status are left out, because only a 2026 list exists.
- Corridors that later became unmeasurable stay in the starting list: {total - left["Measured"]} of {total:,} ({100 * (total - left["Measured"]) / total:.0f}%). Reasons: {", ".join(f"{k.lower()} {v}" for k, v in left.items() if k != "Measured")}.

## Limits

- The factors, weights and amount band were chosen with recent data in view, so the later years are not a blind test of the design.
- Only the latest release of the survey exists, with any corrections the World Bank has made. Rankings therefore use past dates, not past copies of the data. The [refresh](reproducibility.md#taking-in-a-new-world-bank-release) now keeps the previous release, so a truer archive can build up.
- The same corridors are picked in several years. Intervals resample corridors to allow for that, but ten years is a short record.
- "Still open" describes prices. It says nothing about demand, entry, customers or profit.
"""
    write("backtest.md", text)


def regression_doc() -> None:
    r = saved("regression")
    s, t, a = r["service_models"], r["same_service_trend"], r["provider_availability"]
    m = s["models"]

    def line(name: str) -> list[str]:
        cells = [FEATURES[name]]
        for outcome in OUTCOMES:
            c = m[outcome]["coefficients"][name]
            low, high = c["ci95_two_way"]
            clear = "**" if low > 0 or high < 0 else ""
            cells.append(f"{clear}{signed(c['estimate'])}{clear} ({span([low, high])})")
        return cells

    base = s["baselines"]
    d = m["total"]["diagnostics"]
    trend = lambda o: t[o]["same_service_change"]  # noqa: E731
    per = lambda c: [0.693 * v for v in (c["estimate"], *c["ci95"])]  # noqa: E731
    avail = [("Between corridors, same quarter", a["typical"]["between_corridors"]), ("Same corridor over time", a["typical"]["within_corridor"]), ("Change on change, next survey", a["change_on_change"]),
             ("Same corridor, providers a year earlier", a["providers_year_earlier"]), ("Same corridor, providers a year later", a["providers_year_later"]),
             ("Same corridor, with both of those held fixed", a["joint_model"]["providers"])]  # fmt: skip
    out = s["leave_one_out"]["bank"]
    text = f"""# Regression and panel analysis

Code: `src/payments_pricing/regression.py`. Results: `reports/results/regression.json`. Everything here is an association. The survey shows which services cost more, not why.

## 1. What goes with a higher price?

**Model.** Cost of each service on its features, with a fixed effect for every corridor and quarter. Each service is therefore compared only with services competing for the same customer at the same time. US$200, last four surveys, {m["total"]["observations"]:,} prices in {m["total"]["clusters"]} corridors.

Percentage points of the amount sent, with 95% intervals. Bold: the interval excludes zero.

{table(["Feature", *OUTCOMES.values()], [line(n) for n in FEATURES])}

**How to read it**

- **Banks cost more through the fee.** Their exchange-rate margin is not clearly different from operators' ({signed(m["fx"]["coefficients"]["bank"]["estimate"])} points, {span(m["fx"]["coefficients"]["bank"]["ci95_two_way"])}).
- **Services started online are cheaper through the fee**, not the margin.
- **Cash pickup carries a wider margin** ({signed(m["fx"]["coefficients"]["received_in_cash"]["estimate"])} points), although its total cost is not clearly higher.
- The features explain {100 * d["within_r_squared"]:.0f}% of price differences inside a corridor. Most of the variation has other sources.

**Intervals.** Prices move together inside a corridor, and one provider sets many prices. Intervals allow for both (two-way clustering). Clustering by corridor alone would put the bank gap at {span(m["total"]["coefficients"]["bank"]["ci95"])} points instead of {span(m["total"]["coefficients"]["bank"]["ci95_two_way"])}, and would make post offices and cash pickup look clearer than they are.

### Against simpler descriptions

{table(["Gap in total cost", "Raw averages", "Same corridor and quarter", "Other features held equal"], [[lab, *[signed(base["total"][n][k]) for k in ("raw_gap", "within_market", "all_features")]] for n, lab in (("bank", "Bank"), ("started_online", "Started online"), ("received_in_cash", "Received in cash"))])}

Cash pickup changes sign. It looks cheaper on average because banks, which are expensive, rarely offer it.

### Is it fragile?

{table(["Version", "Bank", "Started online"], [[k, signed(v["bank"], 0 if "%" in k and "1%" not in k else 1) + ("%" if k.startswith("Logarithm") else ""), signed(v["started_online"], 0 if k.startswith("Logarithm") else 1) + ("%" if k.startswith("Logarithm") else "")] for k, v in s["sensitivity"].items()])}

Leaving out one sending country at a time, the bank gap runs from {out["sending_iso3"]["lowest"][1]:.1f} (without Italy) to {out["sending_iso3"]["highest"][1]:.1f} points. At US$500 it is about a third as large, because fees are mostly fixed.

### Assumptions checked

| Check | Result | What was done |
|---|---|---|
| Features overlap (variance inflation) | Highest {max(d["variance_inflation"].values()):.1f}. Above 5 would be a concern | Nothing needed |
| Equal spread of errors | Rejected. Errors spread {d["residual_sd_bank_pts"]:.1f} points for banks, {d["residual_sd_other_pts"]:.1f} for others | Robust, clustered intervals |
| Bell-shaped errors | Rejected. Skew {d["residual_skewness"]:.1f}, long right tail, {100 * d["share_beyond_4_sd"]:.1f}% beyond four standard deviations | Capped, down-weighted and log versions above agree on direction |
| Independent errors | Rejected by design | Clustering by corridor and provider |

## 2. How much of the fall in cost is real repricing?

**Model.** Every service is compared only with itself over time (fixed effect per service, effect per quarter). {t["service_quarters"]:,} observations of {t["services"]:,} services since 2016 Q2.

{table(["Change, 2016 Q2 to 2025 Q3", "Plain average", "Same services", "95% interval"], [[OUTCOMES[o].split(",")[0], signed(t[o]["plain_change"], 2), signed(trend(o)["estimate"], 2), span(trend(o)["ci95"], 2)] for o in OUTCOMES])}

**About {100 * trend("total")["estimate"] / t["total"]["plain_change"]:.0f}% of the fall in the average came from services cutting their own prices.** The rest came from cheaper services entering the survey and more expensive ones leaving it. Fees fell in both readings. The same services' margins did not fall: the estimate is a small rise that could be zero.

Limits: {100 * t["services_seen_once"]:.0f}% of services appear in one survey only and add nothing here, and just {t["services_seen_at_both_ends"]} appear at both ends. A provider that replaces one product with a cheaper one counts as a change in the mix, although its price did fall.

## 3. Do more providers mean lower prices?

Points of typical provider cost for twice as many providers. {a["corridor_quarters"]:,} corridor-quarters, {a["corridors"]} corridors.

{table(["Comparison", "Change for a doubling", "95% interval"], [[k, signed(per(c)[0]), span(per(c)[1:])] for k, c in avail])}

**Inconclusive.** Corridors with more providers are clearly cheaper. Inside one corridor over time the link is weaker, and whether its interval excludes zero depends on the model. A change in providers from one survey to the next goes with no change in price. The survey also changes which providers it covers, so a new name is not always a new competitor. The data does not settle whether entry lowers prices.

The three cheapest providers get cheaper as the count rises, but that is partly arithmetic: the cheapest of twelve prices is lower than the cheapest of five even if nobody cuts anything.
"""  # fmt: skip
    write("regression.md", text)


def provider_doc() -> None:
    p = saved("provider_history")
    stay, cuts, kinds = p["staying_cheap"], p["fee_cuts"], p["types_and_markets"]
    matched = [r for r in p["matched_change"] if "gap_now" in r]
    thin = [r["provider"] for r in p["matched_change"] if "gap_now" not in r]
    years = sorted({r["year"] for r in p["by_year"]})
    names = sorted({r["provider_name"] for r in p["by_year"]})
    gap = {(r["provider_name"], r["year"]): r for r in p["by_year"]}
    chosen = [y for y in years if y in (2013, 2015, 2017, 2019, 2021, 2023, 2025)]

    def cell(n: str, y: int) -> str:
        r = gap.get((n, y))
        return f"{signed(r['gap'])} ({r['corridors']:.0f})" if r else ""

    wise = next(r for r in matched if r["provider"] == "Wise")
    bank = kinds["bank_gap_matched"]
    same = kinds["same_service_change_since_base"]
    markets = [r for r in kinds["markets"] if r["year"] in (2016, 2019, 2022, 2025)]
    text = f"""# Provider competitiveness over time

Code: `src/payments_pricing/provider_history.py`. US$200. A provider's gap is its cheapest offer minus the median provider in the same corridor and quarter. Negative is cheaper.

**Rules.** At least {p["minimum_corridors"]} corridors for a yearly figure. Changes compare only corridors where the provider was surveyed in both periods. A provider that disappears from the survey is recorded as *not observed*. It may still be trading.

## How firm is the latest order?

Middle corridor in 2025 Q3, with a 95% interval that resamples corridors. The last columns show what single extreme corridors would do to a plain average.

{table(["Provider", "Corridors", "Gap", "95% interval", "Plain average", "Average without the 5% highest and lowest", "Most extreme corridor"], [[r["provider"], r["corridors"], signed(r["gap"], 2), span(r["gap_ci95"], 2), signed(r["average"], 2), signed(r["average_without_extremes"], 2), signed(r["most_extreme"], 1)] for r in p["latest_gaps"]])}

- **WorldRemit, Paysend and Wise are not separable.** Their intervals overlap. All three are clearly below the median provider, and Xoom is clearly above it.
- **The order depends on the measure.** On a plain average Wise would lead, because one corridor (Türkiye to Bulgaria, where banks quoted over 100%) pulls it down. That is why the middle corridor is used.
- Providers serve different corridors. A gap describes surveyed offers, not market share, service quality or what customers chose.

## Gap to the median provider

Middle corridor, with the number of corridors in brackets.

{table(["Provider", *chosen], [[n, *[cell(n, y) for y in chosen]] for n in names])}

## Same corridors, {p["base_year"]} against the latest four surveys

Points, middle corridor, with 95% intervals that resample corridors.

{table(["Provider", "Corridors matched", f"Gap {p['base_year']}", "Gap now", "Change in gap", "Own price", "Market price"], [[r["provider"], r["matched"], signed(r["gap_before"]), signed(r["gap_now"]), f"{signed(r['gap_change'])} ({span(r['gap_ci95'])})", f"{signed(r['price_change'])} ({span(r['price_ci95'])})", signed(r["market_change"])] for r in matched])}

- **Wise's lead shrank by two thirds**, from {signed(wise["gap_before"])} to {signed(wise["gap_now"])} points in the same {wise["matched"]} corridors. Its own price hardly moved. The surveyed market around it became cheaper.
- **MoneyGram and Western Union went from more expensive than the median provider to slightly cheaper**, with lower fees and lower margins.
- {", ".join(thin)} have too few matched corridors for a fair comparison.

## Does being cheap last?

In corridors with six or more providers, {stay["top_three_kept"]:.0f}% of top-three places were still held a year later ({span(stay["top_three_kept_ci95"], 0)}%). A provider outside the top three reached it {stay["reached_from_outside"]:.0f}% of the time. The single cheapest provider kept first place {stay["cheapest_kept"]:.0f}% of the time.

{stay["not_observed_a_year_later"]:.0f}% of provider and corridor pairs were not observed a year later. The share is about the same for cheap providers ({stay["not_observed_if_top_three"]:.0f}%) and others ({stay["not_observed_otherwise"]:.0f}%), so the result above is unlikely to come from who dropped out.

## When a fee falls, does the margin rise?

**No sign of a trade-off.** {cuts["fee_cuts"]:,} fee cuts of {cuts["threshold_pts"]} points or more were followed across {cuts["service_pairs"]:,} pairs of surveys of the same service.

{table(["What happened to the fee", "Margin rose by 0.25 points or more", "95% interval"], [["Cut", f"{cuts['margin_up_after_cut']['share']:.1f}%", span(cuts["margin_up_after_cut"]["ci95"]) + "%"], ["Unchanged", f"{cuts['margin_up_when_fee_same']['share']:.1f}%", span(cuts["margin_up_when_fee_same"]["ci95"]) + "%"], ["Raised", f"{cuts['margin_up_after_rise']['share']:.1f}%", span(cuts["margin_up_after_rise"]["ci95"]) + "%"]])}

Margins rise in about a third of cases whatever the fee does, and slightly more often whenever the fee moves in either direction. Some cuts are offset: where both moves happened, {cuts["cut_and_up_total_cost_not_lower"]:.0f}% left the customer no better off. But that is no more common after a cut than at other times.

## Banks against money transfer operators

In {bank["corridors"]} corridors with both types in {p["base_year"]} and 2025, the gap grew from {bank["before"]:.1f} to {bank["now"]:.1f} points. **Read this with care:**

- The same bank services rose by about {same["Bank"]["change"]:.1f} points, and the same operator services fell by {abs(same["Money transfer operator"]["change"]):.1f}. So roughly {100 * (same["Bank"]["change"] - same["Money transfer operator"]["change"]) / bank["change"]:.0f}% of the widening is repricing. The rest is a change in which banks and services were surveyed.
- A few banks jump sharply. One Italian bank goes from about 3% to 33%. That could be a new tariff or a change in how the survey records fees. The data cannot tell.
- Without Italian senders the gap is {bank["without_italy"]["now"]:.1f} points, up from {bank["without_italy"]["before"]:.1f}.

## UK, Germany and other senders

Corridors fit for ranking.

{table(["Sent from", "Year", "Typical provider %", "Three cheapest %", "Fee %", "FX margin %", "Providers", "Corridors"], [[r["focus_market"], r["year"], f"{r['typical']:.1f}", f"{r['best_three']:.1f}", f"{r['fee']:.1f}", f"{r['fx']:.1f}", f"{r['providers']:.1f}", r["corridors"]] for r in markets])}

UK fees more than halved, while the UK margin stayed near 3% until 2025. In Germany fees and typical prices fell together. Fewer providers were observed in both countries in 2025 than in 2019.
"""  # fmt: skip
    write("provider_history.md", text)


def affordability_doc() -> None:
    a = saved("affordability")
    low = a["same_sender_against_lower_middle"]["coefficients"]["Low income"]
    rows = [
        [g["income_group"], g["corridors"], f"{g['average_published_basis']:.1f}", g["comparable"], f"{g['average']:.1f} ({span(g['average_ci95'])})", f"{g['typical_provider']:.1f}", f"{g['three_cheapest']:.1f}", f"{g['share_of_corridors_above_5pct']:.0f}%"]
        for g in a["by_income_group"] if "average" in g
    ]  # fmt: skip
    text = f"""# Cost and the income of receiving countries

Code: `src/payments_pricing/affordability.py`. US$200, latest survey.

## Why there is no "affordability index"

National income per person was considered and **not used**. It is an average over a whole country. Families who receive remittances are not average, many senders earn far more than the receiving country's average, and the survey holds nobody's income. Dividing a transfer cost by national income would look precise and describe no one.

What can be defended is the World Bank's own country classification, next to the two tests in United Nations target 10.c: an average cost below 3%, and no corridor above 5%.

## Result

{table(["Receiving country", "Corridors", "Average %, all", "Corridors with a comparable amount", "Average % (95% interval)", "Typical provider %", "Three cheapest %", "Corridors above 5%"], rows)}

- **{a["corridors_above_5pct"]} of {a["corridors"]} corridors ({100 * a["corridors_above_5pct"] / a["corridors"]:.0f}%) average above 5%.** With a comparable amount and rate it is {a["comparable_above_5pct"]} of {a["comparable"]} ({100 * a["comparable_above_5pct"] / a["comparable"]:.0f}%).
- Corridors to low-income countries look the most expensive. From the same sending country they cost {signed(low["estimate"])} points more than corridors to lower-middle-income countries, but the interval is {span(low["ci95"])}, so the difference is **not established**. Only {a["by_income_group"][0]["comparable"]} low-income corridors can be compared fairly.
- The table's "all" column shows how much shrunken survey amounts inflate the picture.

## Limits

- The classification describes a country today. Some countries had a different one in earlier years, so no trend is shown.
- Receiving countries differ in distance, currency and rules as well as income.
"""
    write("affordability.md", text)


def metric_dictionary() -> None:
    f = saved("facts")
    g, half = f["global"]["200"], f["global"]["500"]
    china = next(r for r in f["shortlist"] if r["corridor_name"] == "Germany to China")
    newest = next(r for r in f["uk_germany_gaps"] if r["corridor_name"] == "Germany to China")
    like = next(r for r in f["shrunken_amounts"] if r["receiving_region"] == "All regions")
    scored = f["scored_benchmark"]["200"]
    half_up = lambda v: f"{v + 1e-9:.2f}%"  # noqa: E731
    six = [
        ["Global average", half_up(g["average"]), "2025 Q3, one survey", "All 348 corridors", "Simple average of 6,469 services", "Observed prices, averaged"],
        ["Global median", half_up(g["median"]), "2025 Q3, one survey", "All 348 corridors", "Middle service", "Observed"],
        ["Like-for-like average", half_up(like["like_for_like_pct"]), "2025 Q3, one survey", "Services whose amount is really worth US$140 to US$260", "Simple average, from either surveyed amount", "Observed prices, filtered"],
        ["Germany to China, latest", half_up(newest["typical_provider_pct"]), "2025 Q3, one survey", "One corridor, 7 providers", "Median provider, each through its cheapest offer", "Observed"],
        ["Germany to China, four surveys", half_up(china["cost_level_pct"]), "2024 Q3 to 2025 Q3, four surveys", "One corridor", "The same, averaged over the four surveys", "Observed prices, averaged"],
        ["Scored corridors", half_up(scored), "2024 Q3 to 2025 Q3, four surveys", f"{f['opportunity']['eligible_corridors']} corridors fit to be scored", "Median provider per corridor and survey, then a simple average", "Observed prices, averaged"],
    ]  # fmt: skip
    kpis = [
        ["Total cost %", "Fee % + FX margin %", "`fct_transfer_pricing.total_cost_pct`", "Service, quarter, amount", "None. Flags only", "Published by the World Bank, and recalculated", "Lower is cheaper"],
        ["Fee %", "100 × fee ÷ amount sent", "`fee_pct`", "Service, quarter, amount", "None", "Calculated from the observed fee", "Falls as the amount rises"],
        ["FX margin %", "100 × (interbank rate − customer's rate) ÷ interbank rate", "`fx_margin_pct`", "Service, quarter, amount", "Meaningless where the rate is not disclosed", "Published, and recalculated", "0% can mean nothing was converted"],
        ["Average cost", "Mean of total cost %", "`fct_market_trends`", "Quarter, amount", "Rate not disclosed, total missing, sent from Russia", "Calculated", "World Bank basis. Every service counts once, whatever its size"],
        ["Median cost", "Middle total cost %", "`fct_market_trends`", "Quarter, amount", "Same as the average", "Calculated", "Not pulled up by a few very dear services"],
        ["Like-for-like cost", "Mean of total cost %", "`is_real_200`", "Quarter", "Also amounts not worth US$140 to US$260", "Calculated", "Removes the effect of eroded survey amounts"],
        ["FX share of cost", "Mean FX margin ÷ mean total cost", "`fct_market_trends`", "Quarter, amount", "Same as the average", "Calculated", "How much of the cost is not shown as a fee"],
        ["Typical provider", "Median of providers' cheapest offers", "`fct_corridor_summary`", "Corridor, quarter, amount", "Same as the average", "Calculated", "Each provider counts once"],
        ["Three cheapest", "Mean of the three cheapest providers", "`fct_corridor_summary`", "Corridor, quarter, amount", "Same as the average", "Calculated", "Like the World Bank's SmaRT target, without its access and speed conditions"],
        ["Potential saving", "Typical provider − three cheapest", "`customer_gap_pts`", "Corridor, quarter, amount", "Same as the average", "Calculated", "Never a realised saving. No customer choices were observed"],
        ["Lowest fee is not the lowest cost", "Compare the best totals of the lowest-fee and cheapest providers. Count gaps over 0.005 points. Break fee ties by total.", "`sql/04`", "Corridor", "Fewer than four providers", "Calculated", f"{f['fee_only']['200']['affected']} of {f['fee_only']['200']['markets']} ({f['fee_only']['200']['pct_markets_fee_misleads']:.1f}%) at US$200, {f['fee_only']['500']['pct_markets_fee_misleads']:.1f}% at US$500"],
        ["Potential extra cost", "Lowest-fee provider − cheapest provider, in those corridors", "`facts.json`", "Corridor", "Corridors where they are the same", "Calculated", f"US${f['fee_only_when_misled']['extra_usd']:.2f} on US$200. Not money anyone was seen to pay"],
        ["Gap to the median", "Provider's cheapest offer − median provider", "`fct_provider_performance`", "Provider, corridor, quarter", "Tables need 20 corridors", "Calculated", "Middle corridor is shown. Small gaps do not give a firm order"],
        ["Volatility", "Standard deviation over the last 8 observations", "`rolling_8_stddev_pts`", "Provider, corridor", "Same", "Calculated", "Middle corridor"],
        ["Opportunity score", "Weighted sum of five percentiles", "`fct_pricing_opportunity`", "Corridor, strategy", "101 corridors that fail a check", "Calculated with **assumed** weights", "A reason to look closer, not proof of demand or profit"],
        ["Stays in top 20", "Share of 5,000 random weightings that rank the corridor in the top 20", "`opportunity_shortlist.csv`", "Corridor", "Same", "Simulated", "How little the rank depends on the chosen weights"],
        ["Still open", "A year later: most expensive quarter, and a gap at or above the middle", "`backtest.json`", "Corridor, starting year", "Corridors that can no longer be measured", "Calculated", "Describes prices only"],
        ["Compliance route", "\"Review first\" if the receiving country is on an FATF or UK sanctions list", "`jurisdiction_screen.csv`", "Receiving country", "Sending countries are not screened", "Looked up, dated lists", "A first screen, not a legal opinion"],
        ["Scenario price", "Fee + amount × FX margin", "User input", "Transfer", "", "**Assumed**", "Nobody charges this price"],
        ["Contribution per transfer", "Price − processing cost − amount × variable cost %", "User input", "Transfer", "", "**Assumed**", "Not profit of any company"],
        ["Break-even transfers", "Fixed cost ÷ contribution per transfer, rounded up", "User input", "Month", "None if contribution is zero or less", "**Assumed**", "Covers the assumed costs only"],
        ["Extra volume needed", "Current ÷ proposed contribution per transfer − 1", "User input", "Price change", "None if either contribution is zero or less", "**Assumed**", "A requirement, not a forecast"],
    ]  # fmt: skip
    text = f"""# Metric dictionary

Every KPI in the reports: formula, source, grain, exclusions and reading. Figures here are written from the results, so they follow a rebuild.

## Six figures that are easy to confuse

All are for sending US$200. They answer different questions, so they should not be equal.

{table(["Figure", "Value", "Surveys", "Scope", "How it is made", "Status"], six)}

At US$500 the global average is {half_up(half["average"])} and the median {half_up(half["median"])}.

## Which benchmark each simulator uses

{
        table(
            ["Simulator", "Compared with", "For Germany to China, US$200", "Why"],
            [
                [
                    "Web page",
                    "The typical provider in the chosen corridor and amount, **one survey**, 2025 Q3",
                    half_up(newest["typical_provider_pct"]),
                    "345 corridors with multiple services",
                ],
                [
                    "Excel, Corridor Selection",
                    "The same as the web page",
                    half_up(newest["typical_provider_pct"]),
                    "264 rankable corridors per amount",
                ],
                [
                    "Power BI, Opportunities",
                    "The typical provider over **four surveys**: the selected corridor, or the average of the scored corridors",
                    f"{half_up(china['cost_level_pct'])} selected, {half_up(scored)} with nothing selected",
                    "Matches the ranking on the same page",
                ],
            ],
        )
    }

The arithmetic is the same in all three. Only the observed price beside it differs.

## All KPIs

{table(["KPI", "Formula", "Source", "Grain", "Left out", "Status", "Reading"], kpis)}

**Status.** *Observed* or *published* comes from the survey. *Calculated* is arithmetic on observed prices. *Assumed* is typed in by a person and describes no real company.
"""
    write("metric_dictionary.md", text)


def run() -> None:
    backtest_doc()
    regression_doc()
    provider_doc()
    affordability_doc()
    metric_dictionary()
    log.info(
        "wrote backtest.md, regression.md, provider_history.md, affordability.md and metric_dictionary.md"
    )


if __name__ == "__main__":
    run()
