"""Generate the reference documents that describe data, so they always match the models."""

from __future__ import annotations

import json

import yaml

from .config import MANIFEST, ROOT, get_logger
from .stats import query

log = get_logger("reference")
DOCS = ROOT / "docs"


def table(header, rows) -> str:
    line = lambda cells: "| " + " | ".join(str(c).replace("|", "\\|") for c in cells) + " |"  # noqa: E731
    return "\n".join([line(header), line(["---"] * len(header)), *map(line, rows)])


def write(name: str, text: str) -> None:
    DOCS.mkdir(exist_ok=True)
    (DOCS / name).write_text(text.rstrip() + "\n", encoding="utf-8", newline="\n")


def data_dictionary() -> None:
    parts = [
        "# Data dictionary",
        "",
        "Generated from the dbt model descriptions. Percentages are stored as percentages: 6.36 means 6.36%.",
    ]
    types = query(
        "select table_name, column_name, data_type from duckdb_columns() where schema_name = 'marts'"
    ).set_index(["table_name", "column_name"])["data_type"]
    for source in ("_facts.yml", "_dimensions.yml"):
        for model in yaml.safe_load(
            (ROOT / "dbt" / "models" / "marts" / source).read_text("utf-8")
        )["models"]:
            described = {c["name"]: c["description"] for c in model["columns"]}
            actual = types.loc[model["name"]]
            missing = set(actual.index) ^ set(described)
            if missing:
                raise SystemExit(
                    f"{model['name']}: documentation and table disagree on {sorted(missing)}"
                )
            parts += [
                "",
                f"## {model['name']}",
                "",
                model["description"],
                "",
                table(
                    ["Column", "Type", "Meaning"],
                    [[f"`{c}`", actual[c].lower(), described[c]] for c in actual.index],
                ),
            ]
    write("data_dictionary.md", "\n".join(parts))


def source_catalogue() -> None:
    parts = [
        "# Source catalogue",
        "",
        "Generated from `data/manifest.json`, which the pipeline uses to download and verify each file.",
    ]
    for entry in json.loads(MANIFEST.read_text("utf-8")).values():
        parts += ["", f"## {entry['dataset']}", "", table(["", ""], [
            ["Organisation", entry["organisation"]], ["File", f"`{entry['file']}` ({entry['format']}, {entry['bytes']:,} bytes)"], ["Download", entry["url"]], ["Official page", entry["landing_page"]],
            ["Source last updated", entry["resource_updated"] or "Not stated: live service"], ["Retrieved", entry["retrieved"]], ["SHA-256", f"`{entry['sha256']}`" if entry["sha256"] else "Recorded in `raw.source_files` when loaded, because the service revises the file"],
            ["Coverage", entry["coverage"]], ["Licence", entry["licence"]], ["Limits", entry["limitations"]]])]  # fmt: skip
    parts += ["", "## Sources considered and not used", "", table(["Source", "Reason"], [
        ["World Bank / KNOMAD bilateral remittance matrix", "Modelled estimates for a single year. Using them as corridor volumes would present an estimate as a measurement."],
        ["Remittance outflows by country", "Available, but no question needed it. The opportunity score uses inflows to the receiving country."],
        ["Central bank daily exchange rates", "The source already records the interbank rate on the collection day, and the margin was recalculated from it."]])]  # fmt: skip
    write("source_catalogue.md", "\n".join(parts))


def data_quality() -> None:
    counts = query(
        "select count(*) // 2 as source_rows, count(*) as prices, count(*) filter (where is_headline) as headline, count(*) filter (where is_comparable) as comparable from fct_transfer_pricing"
    ).iloc[0]
    reasons = query(
        "select headline_status, count(*) as n, 100.0 * count(*) / sum(count(*)) over () as share from fct_transfer_pricing group by 1 order by 2 desc"
    )
    checks = query(
        "select check_name, dimension, sum(rows_flagged) as flagged, 100 * sum(rows_flagged) / sum(rows_tested) as share, coalesce(sum(rows_flagged) filter (where period_key = (select period_key from dim_date where is_headline_period)), 0) as latest from fct_data_quality group by 1, 2 order by 3 desc"
    )
    years = query(
        "select year, sum(rows_flagged) filter (where check_name = 'Exchange rate not disclosed') as undisclosed, sum(rows_flagged) filter (where check_name like 'Surveyed amount%') as drifted, sum(rows_flagged) filter (where check_name like 'Official rate%') as distorted, sum(rows_flagged) filter (where check_name = 'Total cost missing') as missing from fct_data_quality join dim_date using (period_key) group by 1 order by 1"
    )
    countries = query(
        "select c.country_name, count(*) filter (where not f.is_amount_comparable) as drifted, count(*) filter (where f.fx_status = 'Not disclosed') as undisclosed, count(*) filter (where f.is_rate_distorted) as distorted, count(*) as prices from fct_transfer_pricing f join dim_country c on f.sending_iso3 = c.country_key group by 1 order by drifted + undisclosed + distorted desc, 1 limit 12"
    )
    providers = query(
        "select p.provider_name, count(*) filter (where f.fx_status = 'Not disclosed') as undisclosed, count(*) filter (where f.is_rate_distorted) as distorted, count(*) filter (where f.is_repeat_offer) as repeats, count(*) as prices from fct_transfer_pricing f join dim_provider p using (provider_key) group by 1 order by undisclosed + distorted + repeats desc, 1 limit 12"
    )
    columns = query(
        "select 'fee_lcu' as c, count(*) - count(fee_lcu) as n from fct_transfer_pricing union all select 'applied_rate', count(*) - count(applied_rate) from fct_transfer_pricing union all select 'fx_margin_pct', count(*) - count(fx_margin_pct) from fct_transfer_pricing union all select 'total_cost_pct', count(*) - count(total_cost_pct) from fct_transfer_pricing union all select 'amount_lcu', count(*) - count(amount_lcu) from fct_transfer_pricing union all select 'provider, corridor, period, collected_on', 0"
    )
    names = query(
        "select count(*) as spellings, count(distinct provider_key) as providers from intermediate.int_providers"
    ).iloc[0]
    n = lambda v: f"{int(v):,}"  # noqa: E731
    write("data_quality_report.md", "\n".join([
        "# Data quality report", "", "Generated from the warehouse. No source row is deleted: a problem sets a flag, and each analysis states which flags it respects.", "",
        "## From download to analysis", "", table(["Stage", "Rows", "Change explained by"], [
            ["Surveyed services in the workbook", n(counts.source_rows), "49,491 rows up to 2016 Q1 and 204,469 rows from 2016 Q2"], ["Prices in the fact table", n(counts.prices), "Two amounts per service"],
            ["Used in headline figures", n(counts.headline), "Reasons below"], ["Used to compare corridors", n(counts.comparable), "Also needs a comparable amount, an undistorted rate and parts that add up"]]), "",
        table(["Headline status", "Prices", "Share"], [[r.headline_status, n(r.n), f"{r.share:.2f}%"] for r in reasons.itertuples()]), "",
        "## Checks", "", table(["Check", "Dimension", "Prices flagged", "Share", "In 2025 Q3"], [[r.check_name, r.dimension, n(r.flagged), f"{r.share:.2f}%", n(r.latest)] for r in checks.itertuples()]), "",
        "Referential integrity, accepted values, uniqueness and not-null rules run as dbt tests on every build. Schema drift and altered files stop the load before anything is written.", "",
        "## Missing values", "", table(["Field", "Missing", "Share"], [[r.c, n(r.n), f"{100 * r.n / counts.prices:.2f}%"] for r in columns.itertuples()]), "",
        "## By year", "", table(["Year", "Rate not disclosed", "Amount drifted", "Official rate distorted", "Total missing"], [[r.year, n(r.undisclosed), n(r.drifted), n(r.distorted), n(r.missing)] for r in years.itertuples()]), "",
        "The file holds no services with an undisclosed rate from 2022 onward; the source does not say why. The dollar was strong in 2022 and 2023, so more local amounts were worth well under their nominal value.", "",
        "## Sending countries with the most flags", "", table(["Sent from", "Amount drifted", "Rate not disclosed", "Rate distorted", "All prices"], [[r.country_name, n(r.drifted), n(r.undisclosed), n(r.distorted), n(r.prices)] for r in countries.itertuples()]), "",
        "## Providers with the most flags", "", table(["Provider", "Rate not disclosed", "Rate distorted", "Repeat offers", "All prices"], [[r.provider_name, n(r.undisclosed), n(r.distorted), n(r.repeats), n(r.prices)] for r in providers.itertuples()]), "",
        f"## Provider names\n\n{n(names.spellings)} spellings map to {n(names.providers)} providers. Case, accents, spaces and punctuation are matched automatically. Rebrands and misspellings are in `dbt/seeds/provider_aliases.csv`, each with a reason.",
    ]))  # fmt: skip


def run() -> None:
    data_dictionary()
    source_catalogue()
    data_quality()
    log.info("wrote data_dictionary.md, source_catalogue.md and data_quality_report.md")


if __name__ == "__main__":
    run()
