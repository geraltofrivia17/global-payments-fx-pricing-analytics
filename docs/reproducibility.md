# Rebuild, refresh and use

## Windows

```powershell
git clone <repository-url> global-payments-fx-pricing-analytics
cd global-payments-fx-pricing-analytics
py -3.13 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.lock -e .
payments-pricing all
```

`payments-pricing all` downloads the source (51 MB), builds and tests the warehouse and writes every output. It was last run from an empty folder on 18 December 2026, on Windows with Python 3.13 and on Linux with Python 3.12 for the earlier release. The revised snapshot was rebuilt on macOS with Python 3.13. Run `payments-pricing --help` for single steps. On macOS or Linux use `python3 -m venv .venv && source .venv/bin/activate`.

LibreOffice is optional. Without it the Word and PowerPoint files are still written, but not their PDF copies, and Excel fills in the workbook's numbers when it first opens. Chrome or Edge prints `Executive_Report.pdf`. With neither installed, that file is left as it was.

| Problem | Fix |
|---|---|
| `No matching distribution found for metricflow` | The environment uses Python 3.15 or newer. Delete `.venv` and create it with `py -3.13` or `py -3.12` |
| Download blocked | Follow [data/README](../data/README.md) |
| `does not match the manifest` | The World Bank has replaced the file. Use `payments-pricing refresh`, described below |
| `source columns missing` | The layout changed. Update `stg_rpw__services.sql` and `EXPECTED_COLUMNS` in `ingest.py` |
| `The warehouse … is missing` | Run `payments-pricing all` once. Single steps need its warehouse |
| `The package … is not installed` | The environment is not active, or the install stopped early. Repeat the two lines above |
| `pytest` stops with `Access is denied: …pytest-of-…` | Windows blocks an old temporary folder. Run `pytest --basetemp .pytest_tmp` |
| A published-average test fails | The World Bank revised past data. Compare with the latest report before accepting it |

Settings: copy `.env.example` values into your environment to move the data folder or the warehouse.

### Comparing builds

Use the same three input files for a reproducibility check. Record the exchange-rate API hash because its historical values can change. Compare identifiers, labels, counts and shortlist membership exactly. Round scores and subsequent costs to nine places before rank correlations to preserve ties. Stabilise the shortlist at nine decimals before writing four. Compare remaining numeric CSV and JSON fields with absolute and relative tolerance 1e-8. Report files may differ in fonts and timestamps. The warehouse benchmark uses a separate 1e-9 absolute tolerance.

## Taking in a new World Bank release

```powershell
payments-pricing refresh                       # looks for a newer file on the World Bank site
payments-pricing refresh --file new_file.xlsx  # or uses one you downloaded
payments-pricing outputs                       # updates the results, Power BI data and reference docs
payments-pricing rollback                      # goes back to the release before
```

The refresh works on a copy. A live check can download about 51 MB even when nothing changed. The current warehouse is replaced only at the end, if every check passes.

1. **Look.** It probes the next four quarterly file names. If none is available it downloads the current workbook again to catch same-size revisions. A matching checksum means there is nothing to do.
2. **Read.** A damaged file, a missing sheet or a missing column stops it here.
3. **Compare.** It checks all service columns for each period and ID, including both transfer amounts and rates. It separately reports changes to country records. Missing or duplicate service keys stop the refresh. It refuses a file that loses quarters or a large share of earlier rows.
4. **Build and test.** A full rebuild beside the current one, all dbt tests, then an independent pandas check.
5. **Swap.** The old warehouse, manifest and release setting go to `warehouse/archive/`, then the new ones take their place. If the machine stops halfway, the next run restores the old set first.

Every run writes a short report to `warehouse/refresh/`, including when nothing changed.

**What still needs a person**

- **Words.** A same-quarter revision also clears the previous sign-off. The Excel model, web page, memos, reports and slides contain sentences written for one quarter. They stop with a message until someone has read the text against the new results and updated `text_reviewed_for` in `config/release.json`.
- **Power BI.** `outputs` rewrites the data files and moves the default quarter. Open the report and choose **Refresh**: Desktop has no supported command for this. Then export the PDF again.
- **The backtest years** are fixed in `docs/backtest_protocol.md`. Add a new starting year only with a dated note there.
- **Published figures.** Add the new World Bank averages to `dbt/seeds/` so that the new quarter is checked against print as well.

**Running it on a schedule.** Nothing is scheduled. The World Bank publishes a few times a year and not on fixed dates, so a monthly run of `payments-pricing refresh` in Windows Task Scheduler would be enough.

## Power BI

1. Run `payments-pricing powerbi` so that `powerbi/data/` exists.
2. Open `powerbi/GlobalPaymentsFX.pbip` in Power BI Desktop.
3. Work in a local copy. Keep the portable parameter default in the source repository. Choose **Transform data > Edit parameters** and set `DataFolder` to the full path of `powerbi\data\`, ending with a backslash.
4. Choose **Refresh**. It takes about ten seconds.

Page layout and measures are generated by `powerbi/build/`. Running the step again overwrites layout changes made in Desktop, so make lasting changes in the scripts. Saving as `.pbix` stores survey rows in the file: do not publish it without checking [data licensing](data_licensing.md).

Some tables show only their first rows. The blue buttons open the full tables, and in Desktop a button needs Ctrl and a click. Right-click a corridor or provider to drill through. For a version to read or print, use `reports/Executive_Report.pdf`.

## Excel model

Open `excel/Payments_Pricing_Scenario_Model.xlsx`. Choose a corridor on **Corridor Selection**, choose a scenario and edit the yellow cells on **Assumptions**, then read **Management Summary**. **Pricing Strategies** compares six ways to change the price under an assumed customer response, and **Assumption Drivers** shows which input matters most. Out-of-range inputs are refused, and results show "Check inputs" instead of a wrong number.

## Web page

Open `dashboard/index.html` in a browser. It is one file with no server, login or download, so any static host can serve it.

## Tests

`pytest` builds a small synthetic source, runs the whole warehouse on it and checks behaviour. It needs no download and takes one to two minutes. The tests that open the web page are skipped unless Chrome or Edge is present and `pip install playwright` has been run. `payments-pricing reconcile` checks the real results.
