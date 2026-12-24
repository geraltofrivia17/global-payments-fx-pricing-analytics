# Methodology

## 1. Cost of a transfer

| Quantity | Definition |
|---|---|
| Fee % | 100 × explicit fee ÷ amount sent, both in the sending currency |
| FX margin % | 100 × (interbank rate − customer's rate) ÷ interbank rate |
| Total cost % | Fee % + FX margin % |
| Cost in US$ | Total cost % × nominal amount (US$200 or US$500) |

Both rates are receiving currency per unit of sending currency. A customer's rate below the interbank rate gives a positive margin, which is a cost.

**Illustration with invented values.** A fee of 4 on 200 is 2%. A customer rate of 1.96 against an interbank rate of 2.00 adds a 2% exchange-rate margin. The total cost is 4%, equivalent to 8 units of the sending currency.

**Tolerances.** Parts must add to the published total within 0.05 points, which allows for two-decimal rounding; 471 of 506,643 prices do not and are flagged. A margin recalculated from the rates may differ by 0.5 points, because some quarters store rates with few decimals.

**When the margin is not a price signal**

| `fx_status` | Meaning | Treatment |
|---|---|---|
| Converted | Currency was exchanged | Margin used as published |
| No conversion | Both rates are exactly 1: paid out in the sending currency | Counted in headline averages as the World Bank does. "FX margin % where converted" leaves it out |
| Not disclosed | The provider did not reveal its rate; the source stores 0% | Outside the headline figures |

A margin below −5% means the official rate is not the rate people use. The price is kept in headline averages, as the World Bank keeps it, and left out of comparisons between corridors.

## 2. The headline population

Disclosed rate, total present, not sent from Russia. The methodology sheet of the workbook leaves out providers that do not disclose their rate, and services sent from Russia. The rule reproduces the published global average to two decimals in every one of the 11 quarters compared.

Firms recorded as "Bank / Money Transfer Operator" count in both published groups. In this project's charts they form their own group, so no service is counted twice.

### Why the chart differs from published provider averages

The overview counts each of the 6,469 services once. In the US$200 survey for 2025 Q3, the bank bar covers 992 services classified as bank only. Another 78 bank and operator partnerships have their own bar. The post office bar includes 66 operator partnerships and eight stand-alone services.

| Provider | Chart | Benchmark services | Average of stored totals | Average of fee plus FX | Figure 15 |
|---|---:|---:|---:|---:|---:|
| Bank | 15.40% | 1,070 | 14.98536% | 14.98530% | 14.99% |
| Money transfer operator | 4.66% | 5,446 | 4.72505% | 4.72420% | 4.72% |
| Post office | 4.05% | 8 | 5.58500% | 5.58404% | 5.58% |
| Mobile operator | 4.69% | 23 | 4.68652% | 4.68731% | 4.69% |

For this comparison, use the benchmark flags in `dbt/seeds/provider_types.csv`. They overlap. Adding each service’s fee percentage to its published FX margin before averaging reproduces all four displayed values in [World Bank Issue 54, Figure 15](https://remittanceprices.worldbank.org/sites/default/files/2026-04/RPW_main_report_and_annex_Q325.pdf#page=18). The publisher’s precise calculation is unconfirmed. The adjacent text gives a different mobile figure. The table follows the figure. This sensitivity check is separate from the 52 benchmarks, which use stored totals.

## 3. Amounts that no longer mean US$200

The survey fixed local amounts in 2009. `amount_real_usd` converts them at the official average rate for the year.

- **Comparable amount**: within 30% of nominal. Used for rankings and scoring.
- **Really about US$200**: either tier, when its value is US$140 to US$260. South Africa's "US$500" tier qualifies, at about US$190. Used for the like-for-like average.

The band is a judgement. At 25% the UK and the eurozone drop out in 2022 only because the dollar was strong. Results for bands from 15% to 35% are in `reports/results/statistics.json`.

## 4. Comparing providers

Each provider counts once per corridor, quarter and amount, through its cheapest offer. Providers surveyed on many payment routes therefore weigh no more than others. Rankings and premiums are always inside one corridor. Summary tables need at least 20 corridors.

A provider's gap to the median is summarised by its middle corridor, not its average. In 2025 Q3 the average put Wise 1.32 points below the median provider, but the single corridor Türkiye to Bulgaria, where banks quoted over 100%, supplied more than half of that. The median corridor gives 0.58.

For the fee comparison, start with 348 corridors in 2025 Q3 at US$200. Keep the 318 with at least four providers. Choose the provider with the lowest fee, breaking ties in favour of its best total. Compare that provider’s best total across all its offers with the cheapest provider’s total. The difference exceeds 0.005 percentage points in 102 corridors (32.1%). Only these 102 enter the US$3.88 potential extra cost. The exact lowest-fee offer may be a different service from that provider’s cheapest offer. This is a provider comparison.

`places_lost_after_fx` is the rank on total cost minus the rank on the lowest fee.

## 5. Statistics

| Question | Method | Why |
|---|---|---|
| How stable is the average? | Bootstrap resampling whole corridors, 5,000 draws | Prices in one corridor move together |
| Has cost fallen? | Change in corridors observed at both ends | New corridors cannot drive the result |
| Banks against operators, digital against other | Gap inside each corridor and quarter, one value per corridor, Wilcoxon signed-rank | Removes differences in where providers work; no normality assumed |
| What goes with higher cost? | Regression with corridor-quarter fixed effects, errors clustered by corridor and by provider | Compares services competing for the same customer |
| Do more providers mean lower cost? | Same model between corridors and within a corridor over time | Separates "cheap corridors attract providers" from "entry lowers price" |
| Did the same services get cheaper? | Each service compared only with itself over time | Separates price cuts from changes in who is surveyed |
| Do regions differ? | Mann-Whitney, each region against the rest | Skewed data |

Families of tests use the Holm adjustment. The regression is repeated with costs capped at the 1st and 99th percentiles; conclusions do not change. Every random draw uses a fixed seed. Full results: [regressions](regression.md), [provider history](provider_history.md), [cost by income group](affordability.md).

**What the intervals mean.** The survey picks major corridors and providers. It is not a random sample of transfers. An interval shows how much a result depends on which corridors were surveyed. It does not describe what customers paid on average, which would need volumes.

All results are associations. None shows what would happen if a provider changed its price or channel.

## 6. Opportunity score

A screening tool. Weights are hypothetical and stored in `dbt/seeds/scoring_weights.csv`.

| Factor | Source and calculation | Higher score when | Limit |
|---|---|---|---|
| Cost level | Median provider's cheapest offer, average of four surveys | More expensive | Says nothing about the cost of serving the corridor |
| Persistence | Share of the last 12 surveys above the median corridor | Expensive for longer | Correlated with cost level (0.7) |
| Customer gap | Median provider minus average of three cheapest | Wider | Can mean cheap options already exist. Use of them is not observed |
| Few competitors | Average providers observed | Fewer | Survey coverage, not market share |
| Market size | Remittances received by the country from everywhere, World Bank, 2022 or later | Larger | A country total, not the corridor |

Each factor becomes a percentile from 0 to 100 among eligible corridors. The score is the weighted sum.

**Eligibility.** Four recent surveys, at least four providers, a comparable amount, no more than 5% distorted rates, a recent inflow figure, and no FATF call for action on the receiving country. Missing values are never filled in: the corridor is screened out, with the reason in `opportunity_screened_out.csv`.

**Sensitivity.** Four strategies, 5,000 random weightings, a different scaling, and leaving out each factor in turn. "Consistently high" needs a top-20 place in three of four strategies and in half of the random weightings.

**Tested on the past.** The score was rebuilt for ten earlier years and checked a year later. It beat chance by a wide margin, and cost alone beat it. The weights were left as they were: changing them to fit the past would hide the result. [Backtest](backtest.md), with [rules fixed in advance](backtest_protocol.md).

**Route.** If the three cheapest providers are themselves in the most expensive quarter of corridors, a lower price would undercut them. Whether costs allow one is not known. Otherwise lower-priced alternatives already exist, and further research is needed to establish their accessibility, customer adoption and competitive appeal. The survey shows prices. It does not show what customers choose.

## 7. Pricing scenario

| Output | Formula |
|---|---|
| Price | Fee + amount × FX margin |
| Variable cost | Processing cost + amount × variable cost % |
| Contribution per transfer | Price − variable cost |
| Operating contribution | Contribution × transfers − fixed cost − new customers × acquisition cost |
| Break-even transfers | (Fixed + acquisition cost) ÷ contribution per transfer, rounded up; none if contribution is zero or less |
| Extra volume to offset a cut | Current contribution per transfer ÷ proposed − 1 |

Every cost and volume is an illustrative assumption. The default change in volume after a price cut is zero, because nothing in the data supports another number. The **Pricing Strategies** sheet lets a user assume an elasticity (new volume = volume × (new price ÷ old price) ^ elasticity) and shows the one each strategy would need. None is estimated: the survey holds no volumes. Contribution is not any company's profit.

**Three ways to state the hurdle.** They answer different questions, so they give different numbers. The base case cuts the price from US$7.00 to US$5.00 with US$2.50 of variable cost.

| Statement | Calculation | Result |
|---|---|---|
| Finite change over the whole cut | Price 5.00 ÷ 7.00 − 1; transfers 4.50 ÷ 2.50 − 1 | Price −28.6%, transfers +80% |
| First 1% off today's price | 4.50 ÷ (4.50 − 0.07) − 1 | Transfers +1.6%. The last 1% before US$5.00 needs about +2.0% |
| Constant elasticity over the whole cut | ln(1.80) ÷ ln(5 ÷ 7) | −1.75 |

Dividing 80% by 28.6% gives 2.8, which is neither an elasticity nor the cost of a 1% cut. All three rows say what would be required under assumed costs. None describes how customers behave.

**What a scenario is compared with.** The customer saving is measured against the typical provider, averaged over the last four surveys. With one corridor selected it is that corridor's own figure, the one shown in the ranking: 8.23% for Germany to China, or US$16.45 on US$200. With no corridor selected it is the average of the 247 scored corridors: 4.38%, or US$8.77. Corridors that failed the eligibility checks are left out, because inflation makes their percentages misleading.

## Definitions

Every KPI, with its formula, source, grain, exclusions and reading: [metric dictionary](metric_dictionary.md).
