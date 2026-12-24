# Provider competitiveness over time

Code: `src/payments_pricing/provider_history.py`. US$200. A provider's gap is its cheapest offer minus the median provider in the same corridor and quarter. Negative is cheaper.

**Rules.** At least 20 corridors for a yearly figure. Changes compare only corridors where the provider was surveyed in both periods. A provider that disappears from the survey is recorded as *not observed*. It may still be trading.

## How firm is the latest order?

Middle corridor in 2025 Q3, with a 95% interval that resamples corridors. The last columns show what single extreme corridors would do to a plain average.

| Provider | Corridors | Gap | 95% interval | Plain average | Average without the 5% highest and lowest | Most extreme corridor |
| --- | --- | --- | --- | --- | --- | --- |
| WorldRemit | 108 | −0.83 | −1.16 to −0.46 | −0.84 | −0.87 | +17.0 |
| Paysend | 29 | −0.81 | −1.69 to −0.36 | −0.13 | −1.11 | +30.3 |
| Wise | 127 | −0.58 | −1.09 to −0.32 | −1.32 | −0.73 | −87.3 |
| Walmart2World | 38 | −0.40 | −1.27 to 0.02 | −0.45 | −0.51 | +7.8 |
| Remitly | 159 | −0.39 | −0.64 to −0.19 | −0.52 | −0.47 | −9.0 |
| MoneyGram | 304 | −0.20 | −0.46 to −0.01 | −1.30 | −0.52 | −100.4 |
| Western Union | 334 | 0.00 | 0.00 to 0.03 | +0.02 | +0.10 | −70.5 |
| Ria | 196 | +0.05 | 0.00 to 0.36 | +0.47 | +0.50 | −13.6 |
| Xoom | 58 | +1.49 | 0.98 to 1.74 | +1.50 | +1.54 | +6.5 |

- **WorldRemit, Paysend and Wise are not separable.** Their intervals overlap. All three are clearly below the median provider, and Xoom is clearly above it.
- **The order depends on the measure.** On a plain average Wise would lead, because one corridor (Türkiye to Bulgaria, where banks quoted over 100%) pulls it down. That is why the middle corridor is used.
- Providers serve different corridors. A gap describes surveyed offers, not market share, service quality or what customers chose.

## Gap to the median provider

Middle corridor, with the number of corridors in brackets.

| Provider | 2013 | 2015 | 2017 | 2019 | 2021 | 2023 | 2025 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| MoneyGram | +0.4 (179) | +0.2 (197) | +0.3 (278) | −0.2 (302) | −0.2 (294) | −0.1 (289) | −0.2 (288) |
| Paysend |  |  |  |  |  |  | −0.9 (22) |
| Remitly |  |  |  | −1.1 (53) | −0.2 (74) | 0.0 (132) | −0.3 (150) |
| Ria | −0.1 (92) | −0.1 (94) | 0.0 (135) | +0.3 (161) | +0.2 (174) | +0.4 (181) | +0.1 (187) |
| Walmart2World |  |  |  | +0.5 (40) | +0.4 (38) | +0.1 (37) | −1.0 (37) |
| Western Union | 0.0 (188) | 0.0 (208) | +0.2 (307) | −0.2 (323) | −0.1 (312) | −0.1 (310) | −0.1 (307) |
| Wise |  |  | −3.3 (54) | −2.4 (63) | −1.6 (90) | −1.3 (126) | −0.8 (120) |
| WorldRemit | −1.7 (26) | −1.0 (45) | −1.0 (147) | −0.4 (181) | −0.1 (163) | −0.8 (147) | −0.8 (105) |
| Xoom |  |  |  | 0.0 (45) | +0.6 (43) | +1.0 (42) | +1.0 (51) |

## Same corridors, 2017 against the latest four surveys

Points, middle corridor, with 95% intervals that resample corridors.

| Provider | Corridors matched | Gap 2017 | Gap now | Change in gap | Own price | Market price |
| --- | --- | --- | --- | --- | --- | --- |
| Wise | 32 | −3.3 | −1.1 | +1.7 (0.5 to 2.5) | −0.3 (−0.6 to 0.1) | −1.2 |
| WorldRemit | 79 | −1.1 | −0.8 | +0.4 (0.1 to 0.9) | −1.9 (−2.8 to −1.1) | −2.3 |
| Western Union | 245 | +0.6 | −0.2 | −0.5 (−0.9 to −0.3) | −2.2 (−2.5 to −1.8) | −1.5 |
| MoneyGram | 227 | +0.5 | −0.2 | −1.0 (−1.3 to −0.7) | −2.9 (−3.4 to −2.2) | −1.7 |
| Xoom | 16 | +0.1 | +0.3 | +0.2 (−0.4 to 1.5) | −0.2 (−0.8 to 0.9) | −0.4 |
| Ria | 124 | 0.0 | +0.3 | +0.5 (0.0 to 0.9) | −1.6 (−2.2 to −1.1) | −1.9 |

- **Wise's lead shrank by two thirds**, from −3.3 to −1.1 points in the same 32 corridors. Its own price hardly moved. The surveyed market around it became cheaper.
- **MoneyGram and Western Union went from more expensive than the median provider to slightly cheaper**, with lower fees and lower margins.
- Paysend, Remitly, Walmart2World have too few matched corridors for a fair comparison.

## Does being cheap last?

In corridors with six or more providers, 64% of top-three places were still held a year later (62 to 65%). A provider outside the top three reached it 15% of the time. The single cheapest provider kept first place 44% of the time.

11% of provider and corridor pairs were not observed a year later. The share is about the same for cheap providers (12%) and others (11%), so the result above is unlikely to come from who dropped out.

## When a fee falls, does the margin rise?

**No sign of a trade-off.** 6,957 fee cuts of 0.25 points or more were followed across 108,299 pairs of surveys of the same service.

| What happened to the fee | Margin rose by 0.25 points or more | 95% interval |
| --- | --- | --- |
| Cut | 32.4% | 31.0 to 33.7% |
| Unchanged | 30.5% | 29.7 to 31.4% |
| Raised | 33.7% | 32.1 to 35.3% |

Margins rise in about a third of cases whatever the fee does, and slightly more often whenever the fee moves in either direction. Some cuts are offset: where both moves happened, 39% left the customer no better off. But that is no more common after a cut than at other times.

## Banks against money transfer operators

In 124 corridors with both types in 2017 and 2025, the gap grew from 1.8 to 6.5 points. **Read this with care:**

- The same bank services rose by about 2.4 points, and the same operator services fell by 0.5. So roughly 60% of the widening is repricing. The rest is a change in which banks and services were surveyed.
- A few banks jump sharply. One Italian bank goes from about 3% to 33%. That could be a new tariff or a change in how the survey records fees. The data cannot tell.
- Without Italian senders the gap is 5.2 points, up from 1.8.

## UK, Germany and other senders

Corridors fit for ranking.

| Sent from | Year | Typical provider % | Three cheapest % | Fee % | FX margin % | Providers | Corridors |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Germany | 2016 | 6.9 | 4.3 | 6.7 | 1.8 | 7.2 | 23 |
| Germany | 2019 | 5.9 | 3.3 | 5.2 | 2.6 | 8.5 | 23 |
| Germany | 2022 | 4.7 | 2.0 | 4.6 | 1.8 | 8.2 | 22 |
| Germany | 2025 | 4.0 | 2.5 | 3.8 | 1.7 | 6.9 | 20 |
| Other | 2016 | 6.5 | 4.2 | 5.3 | 1.9 | 8.8 | 244 |
| Other | 2019 | 5.6 | 3.3 | 4.4 | 2.1 | 9.6 | 240 |
| Other | 2022 | 4.8 | 2.8 | 3.9 | 2.1 | 8.7 | 222 |
| Other | 2025 | 4.6 | 2.7 | 4.0 | 1.7 | 8.2 | 216 |
| United Kingdom | 2016 | 6.4 | 3.8 | 5.1 | 2.8 | 8.9 | 30 |
| United Kingdom | 2019 | 5.6 | 3.4 | 4.6 | 3.1 | 8.8 | 32 |
| United Kingdom | 2022 | 4.3 | 2.4 | 3.2 | 3.2 | 9.6 | 32 |
| United Kingdom | 2025 | 3.8 | 2.4 | 2.4 | 2.7 | 7.6 | 32 |

UK fees more than halved, while the UK margin stayed near 3% until 2025. In Germany fees and typical prices fell together. Fewer providers were observed in both countries in 2025 than in 2019.
