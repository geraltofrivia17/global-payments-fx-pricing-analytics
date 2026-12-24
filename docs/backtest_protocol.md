# Backtest protocol

Written and committed before any backtest result was calculated. Results are in [backtest](backtest.md).

## Question

If the opportunity score had been used in the past, would its top corridors still have been open a year later, and would a simpler rule have done as well?

## What is already known, so this is not a blind test

- The score's five factors, its weights and the 30% amount band were chosen in December 2026 with the latest surveys in view.
- Corridor cost is known to persist: 75% of the dearest quarter is still there four surveys later. Any rule based on cost should therefore beat chance. Beating chance proves little. Beating **cost alone** is the test that matters.
- Only the latest release of the survey is available. If the World Bank corrected old prices, the corrections are included. A true archive of past releases does not exist here.

## Information allowed at each starting point

| Input | Rule |
|---|---|
| Prices | Surveys up to and including the starting survey |
| Cost, gap, providers, spread | Average of the last four surveys |
| Persistence | Last twelve surveys, or as many as exist |
| Value of the survey amount | Official exchange rate of the previous calendar year, because the current year's average is not yet known |
| Market size | Remittances received two calendar years earlier, to allow for publication delay |
| Sanctions and FATF status | Not used. Only a 2026 snapshot is available, and using it would leak the future |

A corridor is eligible with four recent surveys, four or more providers on average, an amount within 30% of US$200, at most 5% distorted rates, and a market size. Corridors that later leave the survey stay in the starting list.

## Starting points

The second-quarter survey of each year from 2015 to 2024: ten starting points, so one-year outcomes do not overlap.

- **Development:** 2015 to 2021.
- **Holdout:** 2022, 2023 and 2024. Reported separately and not used to change anything.

## Rules compared

The four existing strategies; equal weights; cost alone; customer gap alone; price spread alone (interquartile range); fewest providers alone; market size alone; and the latest single survey's cost. Each picks 20 corridors. Chance is the share of eligible corridors that meet the outcome.

## Outcomes, four surveys later

**Primary: lasting opening.** The corridor is still dear (typical provider cost in the top quarter of the starting list) **and** a lower price is still shown to be possible (gap between the typical provider and the three cheapest at or above the middle of the list).

**Secondary:** cost, three-cheapest cost and gap against the middle of the list; whether the three cheapest are still in the dearest quarter; the primary outcome eight surveys later; rank correlation between score and later cost; and changes in cost, fee, margin, providers and spread.

A corridor that cannot be measured later (left the survey, fewer than four providers, shrunken amount, distorted rate) is excluded from the main figure and counted. The figure is then repeated with every missing corridor counted as a miss, and as a success.

## Decision rule, fixed in advance

The headline strategy is **evidence-led**. It adds information beyond cost alone only if:

1. its hit rate over all ten starting points is higher, with a 95% interval for the difference above zero (resampling whole corridors, 5,000 draws), **and**
2. its hit rate is also higher in the holdout.

Otherwise the report says that no advantage was shown.

A hit means prices stayed open. It does not mean a provider would have entered, won customers or made money.

## Correction, 18 December 2026

Nothing above was changed after the results. One mistake in carrying it out was found and put right: Costa Rica to Nicaragua is quoted in US dollars and meets the rules, but a data check had wrongly left it out from 2015 to 2021. See [backtest](backtest.md#a-correction-made-after-the-first-results).
