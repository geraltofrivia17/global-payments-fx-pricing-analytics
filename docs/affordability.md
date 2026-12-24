# Cost and the income of receiving countries

Code: `src/payments_pricing/affordability.py`. US$200, latest survey.

## Why there is no "affordability index"

National income per person was considered and **not used**. It is an average over a whole country. Families who receive remittances are not average, many senders earn far more than the receiving country's average, and the survey holds nobody's income. Dividing a transfer cost by national income would look precise and describe no one.

What can be defended is the World Bank's own country classification, next to the two tests in United Nations target 10.c: an average cost below 3%, and no corridor above 5%.

## Result

| Receiving country | Corridors | Average %, all | Corridors with a comparable amount | Average % (95% interval) | Typical provider % | Three cheapest % | Corridors above 5% |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Low income | 48 | 10.2 | 25 | 7.2 (5.2 to 9.7) | 6.8 | 4.9 | 60% |
| Lower middle income | 178 | 6.2 | 142 | 5.0 (4.6 to 5.4) | 4.0 | 2.3 | 42% |
| Upper middle income | 102 | 6.8 | 79 | 6.1 (5.6 to 6.8) | 4.7 | 2.6 | 57% |
| High income | 20 | 10.4 | 18 | 4.7 (4.0 to 5.6) | 3.1 | 2.0 | 28% |

- **186 of 348 corridors (53%) average above 5%.** With a comparable amount and rate it is 125 of 264 (47%).
- Corridors to low-income countries look the most expensive. From the same sending country they cost +2.0 points more than corridors to lower-middle-income countries, but the interval is −0.8 to 4.9, so the difference is **not established**. Only 25 low-income corridors can be compared fairly.
- The table's "all" column shows how much shrunken survey amounts inflate the picture.

## Limits

- The classification describes a country today. Some countries had a different one in earlier years, so no trend is shown.
- Receiving countries differ in distance, currency and rules as well as income.
