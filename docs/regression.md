# Regression and panel analysis

Code: `src/payments_pricing/regression.py`. Results: `reports/results/regression.json`. Everything here is an association. The survey shows which services cost more, not why.

## 1. What goes with a higher price?

**Model.** Cost of each service on its features, with a fixed effect for every corridor and quarter. Each service is therefore compared only with services competing for the same customer at the same time. US$200, last four surveys, 21,853 prices in 296 corridors.

Percentage points of the amount sent, with 95% intervals. Bold: the interval excludes zero.

| Feature | Total cost | Fee | FX margin, where money is converted |
| --- | --- | --- | --- |
| Bank, against money transfer operator | **+5.1** (2.8 to 7.4) | **+5.1** (2.8 to 7.4) | +0.2 (−0.4 to 0.7) |
| Bank and operator partnership | −0.5 (−2.5 to 1.5) | −0.4 (−2.1 to 1.4) | −0.1 (−1.2 to 0.9) |
| Post office | −1.8 (−3.9 to 0.3) | −1.2 (−3.2 to 0.8) | −0.7 (−1.6 to 0.1) |
| Mobile operator | −1.1 (−4.7 to 2.5) | −1.0 (−4.7 to 2.8) | −0.1 (−0.8 to 0.6) |
| Started online | **−2.3** (−3.4 to −1.2) | **−2.5** (−3.6 to −1.4) | +0.2 (−0.2 to 0.6) |
| Paid in cash, against bank account | +0.1 (−1.3 to 1.4) | −0.3 (−1.6 to 0.9) | **+0.5** (0.0 to 1.0) |
| Paid by card | 0.0 (−0.8 to 0.8) | 0.0 (−0.6 to 0.6) | 0.0 (−0.4 to 0.4) |
| Received in cash, against bank account | +0.6 (−0.3 to 1.5) | −0.2 (−1.0 to 0.6) | **+0.9** (0.3 to 1.4) |
| Received in mobile wallet | **−0.8** (−1.5 to −0.0) | **−1.1** (−2.0 to −0.3) | +0.4 (−0.2 to 1.0) |
| Takes two days or more | **+1.3** (0.2 to 2.4) | **+1.1** (0.3 to 1.9) | +0.3 (−0.4 to 1.0) |

**How to read it**

- **Banks cost more through the fee.** Their exchange-rate margin is not clearly different from operators' (+0.2 points, −0.4 to 0.7).
- **Services started online are cheaper through the fee**, not the margin.
- **Cash pickup carries a wider margin** (+0.9 points), although its total cost is not clearly higher.
- The features explain 25% of price differences inside a corridor. Most of the variation has other sources.

**Intervals.** Prices move together inside a corridor, and one provider sets many prices. Intervals allow for both (two-way clustering). Clustering by corridor alone would put the bank gap at 4.1 to 6.1 points instead of 2.8 to 7.4, and would make post offices and cash pickup look clearer than they are.

### Against simpler descriptions

| Gap in total cost | Raw averages | Same corridor and quarter | Other features held equal |
| --- | --- | --- | --- |
| Bank | +6.1 | +6.4 | +5.1 |
| Started online | −2.7 | −3.3 | −2.3 |
| Received in cash | −0.2 | −0.3 | +0.6 |

Cash pickup changes sign. It looks cheaper on average because banks, which are expensive, rarely offer it.

### Is it fragile?

| Version | Bank | Started online |
| --- | --- | --- |
| Main model | +5.1 | −2.3 |
| Extreme 1% at each end capped | +4.8 | −2.2 |
| US$500 instead of US$200 | +1.8 | −0.9 |
| Logarithm of cost, in % | +62% | −21% |
| Outliers down-weighted (Huber) | +4.5 | −1.6 |

Leaving out one sending country at a time, the bank gap runs from 4.0 (without Italy) to 5.9 points. At US$500 it is about a third as large, because fees are mostly fixed.

### Assumptions checked

| Check | Result | What was done |
|---|---|---|
| Features overlap (variance inflation) | Highest 2.7. Above 5 would be a concern | Nothing needed |
| Equal spread of errors | Rejected. Errors spread 7.3 points for banks, 3.0 for others | Robust, clustered intervals |
| Bell-shaped errors | Rejected. Skew 1.8, long right tail, 1.0% beyond four standard deviations | Capped, down-weighted and log versions above agree on direction |
| Independent errors | Rejected by design | Clustering by corridor and provider |

## 2. How much of the fall in cost is real repricing?

**Model.** Every service is compared only with itself over time (fixed effect per service, effect per quarter). 154,012 observations of 20,806 services since 2016 Q2.

| Change, 2016 Q2 to 2025 Q3 | Plain average | Same services | 95% interval |
| --- | --- | --- | --- |
| Total cost | −1.73 | −0.62 | −0.92 to −0.33 |
| Fee | −1.61 | −0.80 | −1.01 to −0.58 |
| FX margin | −0.12 | +0.17 | −0.05 to 0.39 |

**About 36% of the fall in the average came from services cutting their own prices.** The rest came from cheaper services entering the survey and more expensive ones leaving it. Fees fell in both readings. The same services' margins did not fall: the estimate is a small rise that could be zero.

Limits: 26% of services appear in one survey only and add nothing here, and just 504 appear at both ends. A provider that replaces one product with a cheaper one counts as a change in the mix, although its price did fall.

## 3. Do more providers mean lower prices?

Points of typical provider cost for twice as many providers. 11,666 corridor-quarters, 338 corridors.

| Comparison | Change for a doubling | 95% interval |
| --- | --- | --- |
| Between corridors, same quarter | −1.0 | −1.3 to −0.6 |
| Same corridor over time | −0.3 | −0.7 to 0.1 |
| Change on change, next survey | −0.1 | −0.5 to 0.4 |
| Same corridor, providers a year earlier | −0.6 | −1.1 to −0.1 |
| Same corridor, providers a year later | −0.2 | −0.5 to 0.1 |
| Same corridor, with both of those held fixed | −0.5 | −0.9 to −0.1 |

**Inconclusive.** Corridors with more providers are clearly cheaper. Inside one corridor over time the link is weaker, and whether its interval excludes zero depends on the model. A change in providers from one survey to the next goes with no change in price. The survey also changes which providers it covers, so a new name is not always a new competitor. The data does not settle whether entry lowers prices.

The three cheapest providers get cheaper as the count rises, but that is partly arithmetic: the cheapest of twelve prices is lower than the cheapest of five even if nobody cuts anything.
