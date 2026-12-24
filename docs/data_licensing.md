# Data licensing

What the sources say, and what this repository does about it. This is a reading of public pages, not legal advice. Pages checked on 18 December 2026.

| Source | Stated licence | How it is used here |
|---|---|---|
| World Bank, Remittance Prices Worldwide | **Creative Commons Attribution 4.0**, access class Public, on the [Data Catalog page](https://datacatalog.worldbank.org/search/dataset/0037898/remittance-prices-worldwide) | Analysis and averages, with attribution. Survey rows are not included |
| World Bank, remittance inflows | Open Database License (ODbL) | One figure per receiving country feeds the market-size factor. Percentile scores and the inflow figure appear in `reports/results/` |
| World Bank, World Development Indicators PA.NUS.FCRF | Creative Commons Attribution 4.0 | Converts survey amounts to US dollars |

## The words "Restricted Data" in the workbook

The workbook's first sheet shows the words "Terms of use: Restricted Data". Read alone they look like a label on the file. They are the title of a link. The text box beside them, and the survey's [download page](https://remittanceprices.worldbank.org/data-download), say:

- The data may be copied, distributed, adapted and included in other products, for commercial and noncommercial purposes, at no cost.
- The attribution below is required, and World Bank endorsement must not be claimed.
- Some data in World Bank datasets belongs to others. A linked list should be checked before reuse. That [list](https://data.worldbank.org/restricted-data) now says only that conditions are in each dataset's metadata. This dataset's metadata is the catalogue page above: CC BY 4.0, Public.

So the sources agree. One question is left: the survey is collected by a commercial company, FXC Intelligence, and no page says whether it keeps any rights in single provider quotes.

## What is in this repository

| Material | Included | Why |
|---|---|---|
| Code, SQL and transformation rules | Yes, MIT License | Original work |
| Averages, rankings and statistics | Yes, with attribution | Derived results, allowed by CC BY 4.0 |
| Charts, screenshots, PDF files and videos | Yes, with attribution | Show averages only |
| Web page and Excel workbook | Yes, with attribution | Hold averages by corridor and provider, not survey rows |
| World Bank workbook | No | Downloaded by the pipeline and checked against its SHA-256 |
| Row-level tables: warehouse, Power BI data files | No | Rebuilt locally. Left out until the question above is answered |
| `.pbix` file | No | It embeds row-level prices. The report is stored as a Power BI project, which holds no data |
| `config/world_bank_report_53.csv` | Yes, with attribution | Figures printed in a public World Bank report, used as a test |

### Release checks

The public comparison excludes corridor prices based on a single surveyed service in both the current table and its history. The full survey still feeds the overall statistics. Excel uses only rankable corridors. The source spot checks publish counts alone. The worked fee example is synthetic. These safeguards apply to the packaged snapshot. Development history and local Power BI data stay private.

## Required attribution

> The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org

The World Bank does not endorse this analysis. Provider names identify the services surveyed and imply no affiliation. The World Bank's data has been changed: prices were filtered, matched and averaged as described in [methodology](methodology.md).

The code is under the MIT License. Charts and tables derived from the data keep the data's attribution requirement.
