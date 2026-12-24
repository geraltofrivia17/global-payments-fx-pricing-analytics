# Global Payments & FX Pricing Analytics

In 2025 Q3, the average quote for sending US$200 abroad was **US$12.73**. The fee accounted for US$8.87. The exchange rate accounted for the remaining 30% of the cost.

The analysis uses **507,920 prices from 253,960 World Bank survey records** across 378 country pairs from 2011 to 2025 Q3. The quotes come from Remittance Prices Worldwide. The provider considering a new route is hypothetical.

![Power BI overview page](assets/screenshots/power_bi_overview.png)

## What the data shows (2025 Q3, sending US$200)

- **Sending costs 6.36% on average, but half of services cost 4.13% or less.** A few very expensive services lift the average.
- **Fees fell while exchange-rate margins barely moved.** In corridors observed in both 2011 and 2025, cost fell 2.1 points, almost all of it fees. The margin was 22% of cost in 2011 and is 30% now.
- **Changes in the survey explain most of the decline.** Since 2016 the average fell 1.7 points, but the same services cut prices by only 0.6. The rest comes from which services are surveyed.
- **The lowest-fee provider cost more overall in 102 of 318 eligible corridors (32.1%).** Each had at least four providers. Across those 102 corridors the potential extra cost averaged US$3.88.
- **On the same routes, banks cost 5.7 points more than money transfer operators** (95% interval 4.7 to 6.8).
- **Part of Sub-Saharan Africa's high cost is a measurement effect.** The survey's local amounts were set in 2009. Where currencies fell, "US$200" may now be worth US$14, so fixed fees take up a larger share of the transfer. The published 8.5% falls to between 6.0% and 7.8% on amounts still worth roughly US$200.
- **Wise's lead has shrunk, from 3.3 points below the median provider in 2017 to 1.1 now**, in the same 32 corridors. Its own price hardly moved. The surveyed market became cheaper.

## Recommendation

**Investigate Germany to China first.** Over the last four surveys, even the three cheapest providers averaged 5.4%. The corridor ranked 10th out of 247 on cost alone and stayed in the top 20 in 94% of 5,000 trials with different weights. No other corridor appeared as often. For transfers from the UK, Rwanda ranked highest under the default weights. Its position varied with the strategy.

Before committing to either route, check transfer volumes, licence requirements and payout costs. The survey cannot establish whether a provider can profitably beat the quoted prices.

### How the shortlist performed

Each year from 2015 to 2024, the analysis ranked corridors using only surveys dated up to that point. Four surveys later, 74% of those top 20 picks were still in the most expensive quarter of corridors, with a gap to the three cheapest providers at least as large as the median gap. Random selection achieved 18%.

Ranking by cost alone did better at 82.5%. Customer affordability reached 83.2%, a difference too small to distinguish reliably. Use cost alone for the initial screen. [Backtest results](docs/backtest.md).

[One-page decision memo](reports/Decision_Summary.pdf) · [Executive report, 10 pages](reports/Executive_Report.pdf) · [Management memo](reports/Executive_Memo.pdf) · [Slides](presentations/Management_Presentation.pdf) · [Full findings](reports/Findings_Report.pdf) · [Power BI pages as PDF](reports/Power_BI_Report.pdf)

## Dashboard and walkthroughs

- **Videos, captioned or on-screen, no sound:** [90-second overview](assets/videos/recruiter_overview.mp4) and [five-minute technical walkthrough](assets/videos/technical_walkthrough.mp4), both built from still pages, and a [70-second recording of the working web page](assets/videos/browser_demo_recording.mp4).
- **Browser version:** The overall figures cover 348 corridors. The comparison lists 345 with multiple services. Download [dashboard/index.html](dashboard/index.html) and open it. One file, no server or login.

| True cost and FX margin | Opportunities and scenarios |
|---|---|
| ![True cost page](assets/screenshots/power_bi_true_cost.png) | ![Opportunities page](assets/screenshots/power_bi_opportunities.png) |
| **Evidence and track record** | **Providers and competitors** |
| ![Evidence page](assets/screenshots/power_bi_evidence.png) | ![Providers page](assets/screenshots/power_bi_providers.png) |

The overview’s provider chart counts each service once and groups partnerships separately. [How this compares with World Bank Figure 15](docs/methodology.md#why-the-chart-differs-from-published-provider-averages). The PDF is a seven-page export from the refreshed Power BI Desktop report. The screenshots come from that export. Reopen and refresh the project in Desktop to use the filters.

## How it is built

```mermaid
flowchart LR
  A[World Bank files] -->|checksum, schema check| B[(DuckDB)]
  B --> C[dbt<br/>22 models, 237 tests]
  C --> D[Statistics and scoring]
  C --> E[Power BI]
  C --> F[Excel model]
  C --> G[Web page]
  D --> E
  D --> H[Memos, slides, PDF reports]
  A -.->|separate pandas path| R[Reconciliation]
  C -.-> R
```

| Area | Tools | Where |
|---|---|---|
| Warehouse | DuckDB, dbt Core | [dbt/](dbt), [architecture and data model](docs/architecture.md) |
| SQL analysis | Window functions, medians, point-in-time backtest | [eleven business questions](sql/README.md) |
| Business intelligence | Power BI (TMDL, 109 DAX measures, Power Query) | [powerbi/](powerbi), [measure catalogue](docs/dax_measures.md) |
| Commercial model | Excel, formula-driven, scenarios, six pricing strategies, what drives the result | [workbook](excel/Payments_Pricing_Scenario_Model.xlsx) |
| Statistics | Python, statsmodels, SciPy | [methodology](docs/methodology.md), [regressions](docs/regression.md), [provider history](docs/provider_history.md), [cost by income](docs/affordability.md) |
| New releases | Change detection, safe swap, rollback | [how a release is taken in](docs/reproducibility.md#taking-in-a-new-world-bank-release) |
| Quality | pytest, GitHub Actions, sqlfluff, ruff | [tests/](tests) |

## Method in brief

Total cost % = fee ÷ amount sent + exchange-rate margin, where the margin is the gap between the interbank rate and the customer's rate. That is the World Bank's definition, and it holds on the rows where both parts are published.

Providers are only compared inside the same corridor, each through its cheapest offer. Intervals and regressions are clustered by corridor, because prices within one corridor are not independent. Results are associations: this is a survey, not an experiment. Opportunity scores combine five percentile factors under four hypothetical strategies, then are tested against random weights.

Details: [methodology](docs/methodology.md) · [metric dictionary](docs/metric_dictionary.md) · [decision log](docs/decision_log.md) · [design system](docs/design_system.md)

## Validation

- **50 of 52 figures printed in World Bank reports are reproduced exactly** from the raw rows. The two that differ are shown and examined. A wider test on one report's G20 tables reproduces 318 of 320.
- **53 checks pass.** 38 headline metrics agree between SQL and a separate pandas calculation that starts from the raw workbook, and 15 check the backtest, the shortlist, regressions and other advanced results a second way. Where a metric also appears in Power BI, Excel or the web page, those are compared too.
- No row is silently dropped: each exclusion has a counted reason.

See [reconciliation](docs/reconciliation.md) and [data quality](docs/data_quality_report.md).

## Run it

Python 3.12 or 3.13. Newer versions are not supported yet by dbt's packages (`py --list` shows what is installed). About 2 GB of disk with the packages, and a 51 MB download.

```powershell
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.lock -e .
payments-pricing all
```

`pytest` runs the whole pipeline on invented data in one to two minutes, with no download. Power BI refresh, Excel use and troubleshooting: [rebuild guide](docs/reproducibility.md).

## Limits

- Survey quotes, not transactions: no volumes, customers, market shares, costs or profits.
- The latest survey is 2025 Q3. 2025 Q2 was not collected.
- Savings are potential. Nobody's choice of provider was observed. Costs and volumes in the pricing model are assumptions.

More in [known limitations](docs/known_limitations.md). Useful next steps would be real transaction volumes by corridor, payout and compliance costs, and a price check by hand for the shortlisted corridors.

## Data and licence

Source: The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org. Not endorsed by the World Bank or any provider named. The licence is Creative Commons Attribution 4.0. Survey rows are not included here: the pipeline downloads them. See [data licensing](docs/data_licensing.md).

Code: [MIT](LICENSE).
