# Backtest of the opportunity score

Rules were fixed first, in [backtest_protocol.md](backtest_protocol.md), and committed before any result was calculated. Code: `src/payments_pricing/backtest.py`. The whole test is repeated as one SQL query in `sql/11_backtest_of_the_opportunity_score.sql`, and the two agree.

## Answer

**The score finds corridors that stay open, but ranking on cost alone does it better.**

A corridor counts as still open when, four surveys later, it is still in the most expensive quarter of corridors and its gap to the three cheapest providers is at or above the middle corridor's. Of the corridors the evidence-led score picked, 74% were still open, against 18% for a corridor taken at random. Ranking on cost alone reached 82%. The difference is −8.9 points (95% interval −16.5 to −1.9), and cost alone also leads in the holdout years. By the rule set in advance, the score **did not show any advantage over cost alone**.

## What this changes

- Cost should do the screening. The other factors are commercial preferences. They do not make the list better at predicting where prices stay high.
- Two factors are not about price, and they pull the score down on this test. Corridors picked for few providers (15%) or for a large receiving market (14%) were open *less* often than chance. They may still matter to a business, because a larger market is worth more. That is a choice, not evidence.
- The shortlist now shows each corridor's rank on cost alone. Germany to China passes both tests.
- The weights were not changed after seeing this result. Tuning them to the past would only make the past look better.

## Why cost alone is the default, although customer affordability scored higher

The customer affordability strategy had 153 of 184 measured picks still open (83.2%). Cost alone had 146 of 177 (82.5%). Charts show whole percentages. Before rounding, the gap is 0.7 points. It is not statistically clear: the 95% interval runs from −5.1 to 6.4 points, and the two lists share 152 of 200 picks. Affordability gives 40% of its weight to cost and 50% to persistence and the customer gap, so it is close to a cost ranking already.

Cost alone is recommended for three reasons.

1. **It was the benchmark named before the test.** Switching to whichever rule came out on top afterwards would be picking a winner by chance.
2. **It ranks on one observed price and needs no weights.** Nobody has to defend a 25% weight.
3. **No clear performance is given up.**

**Picks that could not be measured.** Each rule made 200 picks, 20 in each of ten years. A year later 16 affordability picks and 23 cost-alone picks could not be measured, because the survey amount had shrunk, fewer than four providers were seen or the rate was distorted. They are left out of the main rates, as the protocol says. The protocol also asks for two extremes:

| Unmeasured picks counted as | Affordability | Cost alone | Gap and 95% interval |
| --- | --- | --- | --- |
| Left out (main result) | 83.2% | 82.5% | 0.7 points (−5.1 to 6.4) |
| Closed | 76.5% | 73.0% | 3.5 points (−1.8 to 9.0) |
| Open | 84.5% | 84.5% | 0.0 points (−5.3 to 5.2) |

Zero is inside all three intervals. They come from resampling whole corridors with all their years 5,000 times. A separate cluster-robust formula gives nearly the same main interval, and `payments-pricing reconcile` checks that it does.

**The highest of all eleven rules** is cost in the latest survey alone: 154 of 181 (85.1%). Its lead over cost alone is 2.6 points (−2.1 to 7.5), so it is not clear either. Any of the three is a reasonable first screen.

## All rules

Share of picked corridors still open a year later. Ten starting points, 20 picks each.

| Rule | Still open, of those measured | All years | 2015 to 2021 | Holdout 2022 to 2024 | If unmeasured corridors all failed or all succeeded | Two years later | Rank correlation with later cost |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Latest survey's cost | 154 of 181 | 85.1% | 84.5% | 86.5% | 77.0% to 86.5% | 78.7% | 0.80 |
| Customer affordability | 153 of 184 | 83.2% | 82.7% | 84.3% | 76.5% to 84.5% | 81.4% | 0.77 |
| Cost alone | 146 of 177 | 82.5% | 81.9% | 84.0% | 73.0% to 84.5% | 80.5% | 0.83 |
| Customer gap alone | 141 of 188 | 75.0% | 76.9% | 70.4% | 70.5% to 76.5% | 72.6% | 0.41 |
| Evidence-led | 134 of 182 | 73.6% | 73.3% | 74.5% | 67.0% to 76.0% | 69.0% | 0.74 |
| Competitive pricing | 132 of 185 | 71.4% | 68.7% | 78.4% | 66.0% to 73.5% | 69.4% | 0.68 |
| Equal weights | 115 of 182 | 63.2% | 62.4% | 65.3% | 57.5% to 66.5% | 57.2% | 0.69 |
| Price spread alone | 104 of 189 | 55.0% | 52.9% | 60.4% | 52.0% to 57.5% | 51.9% | 0.38 |
| Market expansion | 93 of 186 | 50.0% | 50.7% | 48.1% | 46.5% to 53.5% | 46.8% | 0.40 |
| Chance | 2,495 measured | 18.2% | 18.8% | 16.8% |  |  |  |
| Fewest providers alone | 25 of 171 | 14.6% | 16.1% | 11.3% | 12.5% to 27.0% | 16.8% | 0.21 |
| Market size alone | 27 of 195 | 13.8% | 14.6% | 12.1% | 13.5% to 16.0% | 12.9% | -0.37 |

## Year by year

| Starting survey | Period | Corridors eligible | Chance | Evidence-led | Cost alone | Picks in common |
| --- | --- | --- | --- | --- | --- | --- |
| 2015 Q2 | Development | 182 | 20% | 65% | 82% | 14 of 20 |
| 2016 Q2 | Development | 180 | 19% | 68% | 74% | 13 of 20 |
| 2017 Q2 | Development | 286 | 18% | 58% | 84% | 11 of 20 |
| 2018 Q2 | Development | 291 | 19% | 75% | 83% | 9 of 20 |
| 2019 Q2 | Development | 295 | 20% | 83% | 88% | 13 of 20 |
| 2020 Q2 | Development | 287 | 18% | 79% | 84% | 9 of 20 |
| 2021 Q2 | Development | 281 | 18% | 84% | 79% | 10 of 20 |
| 2022 Q2 | Holdout | 283 | 18% | 88% | 94% | 14 of 20 |
| 2023 Q2 | Holdout | 265 | 16% | 88% | 85% | 14 of 20 |
| 2024 Q2 | Holdout | 255 | 16% | 53% | 74% | 11 of 20 |

## What happened to picked corridors over the following year

Percentage points, except providers. Picked by the evidence-led score against all other eligible corridors.

| Measure | Start, picked | Start, others | Change, picked | Change, others | 95% interval for the difference |
| --- | --- | --- | --- | --- | --- |
| Typical provider's cost | 11.8 | 5.0 | −0.82 | −0.25 | −1.13 to 0.13 |
| Three cheapest | 5.6 | 3.1 | −0.32 | −0.22 | −0.50 to 0.40 |
| Gap between them | 6.2 | 1.9 | −0.50 | −0.02 | −0.86 to −0.06 |
| Fee | 9.4 | 4.1 | −0.42 | −0.20 | −0.55 to 0.22 |
| FX margin | 2.8 | 2.1 | +0.01 | 0.00 | −0.18 to 0.22 |
| Price spread | 9.3 | 3.4 | −0.08 | −0.03 | −0.75 to 0.61 |
| Providers observed | 8.2 | 9.1 | −0.05 | −0.03 | −0.20 to 0.13 |

Only the gap changed clearly more than elsewhere: it narrowed. Part of that is expected, because corridors chosen for an extreme figure tend to look less extreme later.

## A correction made after the first results

On 18 December 2026 a second calculation, written without the warehouse, found one corridor missing from the starting lists of 2015 to 2021. Costa Rica to Nicaragua is quoted in US dollars, and a data check had read "200 US dollars" as a mislabelled local amount. The protocol includes it, so it was put back. No weight, factor or rule was changed.

One pick changed: affordability went from 154 to 153 of 184 open, and its lead over cost alone from 1.2 to 0.7 points. Every other rule, the decision and the recommendation stayed the same. That one borderline corridor can move the lead this much is another sign that it is not a real difference.

## How the test avoids seeing the future

- Each ranking uses surveys up to its own starting quarter. A software test multiplies every later price by seven and checks that the ranking does not move.
- The value of the survey amount uses the previous year's exchange rate. Market size uses remittances two to four years old.
- Sanctions and FATF status are left out, because only a 2026 list exists.
- Corridors that later became unmeasurable stay in the starting list: 110 of 2,605 (4%). Reasons: survey amount shrank 47, fewer than four providers 38, distorted rate 23, left the survey 2.

## Limits

- The factors, weights and amount band were chosen with recent data in view, so the later years are not a blind test of the design.
- Only the latest release of the survey exists, with any corrections the World Bank has made. Rankings therefore use past dates, not past copies of the data. The [refresh](reproducibility.md#taking-in-a-new-world-bank-release) now keeps the previous release, so a truer archive can build up.
- The same corridors are picked in several years. Intervals resample corridors to allow for that, but ten years is a short record.
- "Still open" describes prices. It says nothing about demand, entry, customers or profit.
