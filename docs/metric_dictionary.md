# Metric dictionary

Every KPI in the reports: formula, source, grain, exclusions and reading. Figures here are written from the results, so they follow a rebuild.

## Six figures that are easy to confuse

All are for sending US$200. They answer different questions, so they should not be equal.

| Figure | Value | Surveys | Scope | How it is made | Status |
| --- | --- | --- | --- | --- | --- |
| Global average | 6.36% | 2025 Q3, one survey | All 348 corridors | Simple average of 6,469 services | Observed prices, averaged |
| Global median | 4.13% | 2025 Q3, one survey | All 348 corridors | Middle service | Observed |
| Like-for-like average | 5.51% | 2025 Q3, one survey | Services whose amount is really worth US$140 to US$260 | Simple average, from either surveyed amount | Observed prices, filtered |
| Germany to China, latest | 8.51% | 2025 Q3, one survey | One corridor, 7 providers | Median provider, each through its cheapest offer | Observed |
| Germany to China, four surveys | 8.23% | 2024 Q3 to 2025 Q3, four surveys | One corridor | The same, averaged over the four surveys | Observed prices, averaged |
| Scored corridors | 4.38% | 2024 Q3 to 2025 Q3, four surveys | 247 corridors fit to be scored | Median provider per corridor and survey, then a simple average | Observed prices, averaged |

At US$500 the global average is 4.09% and the median 2.80%.

## Which benchmark each simulator uses

| Simulator | Compared with | For Germany to China, US$200 | Why |
| --- | --- | --- | --- |
| Web page | The typical provider in the chosen corridor and amount, **one survey**, 2025 Q3 | 8.51% | 345 corridors with multiple services |
| Excel, Corridor Selection | The same as the web page | 8.51% | 264 rankable corridors per amount |
| Power BI, Opportunities | The typical provider over **four surveys**: the selected corridor, or the average of the scored corridors | 8.23% selected, 4.38% with nothing selected | Matches the ranking on the same page |

The arithmetic is the same in all three. Only the observed price beside it differs.

## All KPIs

| KPI | Formula | Source | Grain | Left out | Status | Reading |
| --- | --- | --- | --- | --- | --- | --- |
| Total cost % | Fee % + FX margin % | `fct_transfer_pricing.total_cost_pct` | Service, quarter, amount | None. Flags only | Published by the World Bank, and recalculated | Lower is cheaper |
| Fee % | 100 × fee ÷ amount sent | `fee_pct` | Service, quarter, amount | None | Calculated from the observed fee | Falls as the amount rises |
| FX margin % | 100 × (interbank rate − customer's rate) ÷ interbank rate | `fx_margin_pct` | Service, quarter, amount | Meaningless where the rate is not disclosed | Published, and recalculated | 0% can mean nothing was converted |
| Average cost | Mean of total cost % | `fct_market_trends` | Quarter, amount | Rate not disclosed, total missing, sent from Russia | Calculated | World Bank basis. Every service counts once, whatever its size |
| Median cost | Middle total cost % | `fct_market_trends` | Quarter, amount | Same as the average | Calculated | Not pulled up by a few very dear services |
| Like-for-like cost | Mean of total cost % | `is_real_200` | Quarter | Also amounts not worth US$140 to US$260 | Calculated | Removes the effect of eroded survey amounts |
| FX share of cost | Mean FX margin ÷ mean total cost | `fct_market_trends` | Quarter, amount | Same as the average | Calculated | How much of the cost is not shown as a fee |
| Typical provider | Median of providers' cheapest offers | `fct_corridor_summary` | Corridor, quarter, amount | Same as the average | Calculated | Each provider counts once |
| Three cheapest | Mean of the three cheapest providers | `fct_corridor_summary` | Corridor, quarter, amount | Same as the average | Calculated | Like the World Bank's SmaRT target, without its access and speed conditions |
| Potential saving | Typical provider − three cheapest | `customer_gap_pts` | Corridor, quarter, amount | Same as the average | Calculated | Never a realised saving. No customer choices were observed |
| Lowest fee is not the lowest cost | Compare the best totals of the lowest-fee and cheapest providers. Count gaps over 0.005 points. Break fee ties by total. | `sql/04` | Corridor | Fewer than four providers | Calculated | 102 of 318 (32.1%) at US$200, 44.0% at US$500 |
| Potential extra cost | Lowest-fee provider − cheapest provider, in those corridors | `facts.json` | Corridor | Corridors where they are the same | Calculated | US$3.88 on US$200. Not money anyone was seen to pay |
| Gap to the median | Provider's cheapest offer − median provider | `fct_provider_performance` | Provider, corridor, quarter | Tables need 20 corridors | Calculated | Middle corridor is shown. Small gaps do not give a firm order |
| Volatility | Standard deviation over the last 8 observations | `rolling_8_stddev_pts` | Provider, corridor | Same | Calculated | Middle corridor |
| Opportunity score | Weighted sum of five percentiles | `fct_pricing_opportunity` | Corridor, strategy | 101 corridors that fail a check | Calculated with **assumed** weights | A reason to look closer, not proof of demand or profit |
| Stays in top 20 | Share of 5,000 random weightings that rank the corridor in the top 20 | `opportunity_shortlist.csv` | Corridor | Same | Simulated | How little the rank depends on the chosen weights |
| Still open | A year later: most expensive quarter, and a gap at or above the middle | `backtest.json` | Corridor, starting year | Corridors that can no longer be measured | Calculated | Describes prices only |
| Compliance route | "Review first" if the receiving country is on an FATF or UK sanctions list | `jurisdiction_screen.csv` | Receiving country | Sending countries are not screened | Looked up, dated lists | A first screen, not a legal opinion |
| Scenario price | Fee + amount × FX margin | User input | Transfer |  | **Assumed** | Nobody charges this price |
| Contribution per transfer | Price − processing cost − amount × variable cost % | User input | Transfer |  | **Assumed** | Not profit of any company |
| Break-even transfers | Fixed cost ÷ contribution per transfer, rounded up | User input | Month | None if contribution is zero or less | **Assumed** | Covers the assumed costs only |
| Extra volume needed | Current ÷ proposed contribution per transfer − 1 | User input | Price change | None if either contribution is zero or less | **Assumed** | A requirement, not a forecast |

**Status.** *Observed* or *published* comes from the survey. *Calculated* is arithmetic on observed prices. *Assumed* is typed in by a person and describes no real company.
