# Design system

One set of rules for Power BI, Excel, Word, PowerPoint, the PDF report, the web page and the videos. The values live in [`design.py`](../src/payments_pricing/design.py). A test fails when the Power BI theme or the web page drifts from them.

## Colour

Each colour has one job. A colour is never the only signal: bars carry values, lines carry names, and flagged rows carry words.

| Colour | Hex | Job |
|---|---|---|
| Navy | `#14233A` | Headers, titles, total cost, United Kingdom |
| Blue | `#1F5FA8` | Explicit fee, and any single series |
| Teal | `#1A9385` | Exchange-rate margin, always |
| Amber | `#C9762B` | Illustrative assumptions, or the one item a chart is about |
| Grey | `#6B7A90` | Context: comparisons, targets, earlier periods |
| Blue-grey | `#7A94B8` | The other bars, when one is highlighted |
| Light blue | `#2F7FD1` | Germany, where it is drawn beside the United Kingdom |
| Pale grey | `#F3F5F8` | Page behind white panels |

Every chart colour has a contrast of at least 3 to 1 on white. Text is navy, `#2B3B52` or `#55657A` for notes. All three have a contrast of at least 4.5 to 1 on white and on the page colour. Excel input cells stay yellow with blue text, the usual convention for a model.

## Type and layout

- Segoe UI everywhere, with system fonts behind it on other platforms.
- Smallest text: 10 pt in Power BI and in documents' main text, 9 pt for table cells and notes, 12 pt on slides apart from the source line.
- Panels have no borders. Space and a white background separate them.
- A title states the finding. A line under it gives the period, the amount and the number of corridors, providers and services.

## Words

| Use | Meaning | Not |
|---|---|---|
| Average cost | Every surveyed service counted once | Mean TCC |
| Typical provider | The median provider, each through its cheapest offer | Market price |
| Three cheapest | Average of the three cheapest providers | Best three |
| Like-for-like cost | Only amounts still worth about US$200 | Adjusted cost |
| Exchange-rate margin, or FX margin in tables | Gap to the interbank rate | Spread, hidden fee |
| Still open | A year later: in the most expensive quarter of corridors, with a gap to the three cheapest at or above the middle corridor's | Successful |
| Potential saving | What a customer would save by switching | Saving |
| Expensive, high-cost | | Dear |
| Observed / illustrative | Measured by the survey / assumed here | Actual / estimated |

## Numbers

- Percentages of the amount sent: two decimals in tables, one in text. Changes and gaps are in points, with a sign.
- Money: `US$` before the number, two decimals for one transfer and none for monthly totals.
- Quarters: `2025 Q3`. Corridors: `Germany to China`, with everyday country names.
- Parts are rounded separately, so US$8.87 and US$3.85 sit beside US$12.73.

## Charts

Bars start at zero. Cost components stack in the same order, fee then margin. The United Nations target is a dashed line. Rankings are sorted by the value shown. No pie, 3D or dual-axis charts.
