"""Write the semantic model (TMDL) from the exported Parquet schemas and the measure list.

Run after payments_pricing.powerbi_data. Re-running gives byte-identical files.
"""

from __future__ import annotations

import uuid
from pathlib import Path

import pyarrow.parquet as pq
from measures import MEASURES

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "GlobalPaymentsFX.SemanticModel"
DATA = ROOT / "data"
NAMESPACE = uuid.UUID("6f1b1c52-5d0f-4f0e-9d57-0a1f0f6f2025")

# file -> (table name, description, {source column: (display name, hidden, format, sort-by)})
TABLES = {
    "period": ("Period", "Observed quarters. 2011 Q2, 2011 Q4, 2012 Q2, 2012 Q4 and 2025 Q2 were not collected.", {
        "period_key": ("Period key", True, None, None), "period_label": ("Quarter", False, None, "Period index"),
        "year": ("Year", False, "0", None), "quarter": ("Quarter number", True, "0", None),
        "quarter_start": ("Quarter start", False, "dd mmm yyyy", None), "period_index": ("Period index", True, "0", None),
        "recency": ("Recency", True, "0", None)}),
    "amount": ("Amount", "Surveyed transfer amounts.", {
        "amount_usd": ("Amount US$", True, "0", None), "amount_label": ("Transfer amount", False, None, "Amount US$")}),
    "corridor": ("Corridor", "Sending and receiving country pairs.", {
        "corridor_key": ("Corridor key", True, None, None), "corridor_name": ("Corridor", False, None, None),
        "sending_country": ("From", False, None, None), "receiving_country": ("To", False, None, None),
        "sending_region": ("From region", False, None, None), "receiving_region": ("To region", False, None, None),
        "focus_market": ("Focus market", False, None, None), "observed_quarters": ("Quarters observed", False, "0", None),
        "is_active": ("Is active", True, None, None)}),
    "sending_country": ("Sending Country", "Country role: where the money is sent from.", {
        "country_key": ("Sending key", True, None, None), "country_name": ("Sending country", False, None, None),
        "region": ("Sending region", False, None, None), "income_group": ("Sending income group", False, None, None)}),
    "receiving_country": ("Receiving Country", "Country role: where the money is received.", {
        "country_key": ("Receiving key", True, None, None), "country_name": ("Receiving country", False, None, None),
        "region": ("Receiving region", False, None, None), "income_group": ("Receiving income group", False, None, None),
        "inflow_usd_million": ("Inflows from all countries US$m", False, "#,0", None)}),
    "provider": ("Provider", "Provider identities after name matching.", {
        "provider_key": ("Provider key", True, None, None), "provider_name": ("Provider", False, None, None),
        "provider_group": ("Provider main type", False, None, None), "is_digital_only_mto": ("Is digital-only MTO", False, None, None),
        "corridors_latest": ("Corridors in latest quarter", False, "#,0", None)}),
    "provider_type": ("Provider Type", "World Bank provider classification of each service.", {
        "provider_type_id": ("Provider type id", True, "0", None), "provider_type": ("Detailed type", False, None, None),
        "comparison_group": ("Provider type", False, None, None)}),
    "service": ("Service", "How a transfer is paid for, started, received and timed.", {
        "service_id": ("Service id", True, "0", None), "payment_method": ("Payment method", False, None, None),
        "access_channel": ("Access channel", False, None, None), "receiving_method": ("Receiving method", False, None, None),
        "speed": ("Speed", False, None, "Speed order"), "speed_order": ("Speed order", True, "0", None),
        "digital_status": ("Digital status", False, None, None)}),
    "prices": ("Prices", "Grain: one surveyed service at one transfer amount.", {
        "period_key": ("Period key", True, None, None), "corridor_key": ("Corridor key", True, None, None),
        "sending_iso3": ("Sending ISO3", True, None, None), "receiving_iso3": ("Receiving ISO3", True, None, None),
        "provider_key": ("Provider key", True, None, None), "provider_type_id": ("Provider type id", True, "0", None),
        "service_id": ("Service id", True, "0", None), "amount_usd": ("Amount US$", True, "0", None),
        "fee_pct": ("Fee %", True, "0.00", None), "fx_margin_pct": ("FX margin %", True, "0.00", None),
        "total_cost_pct": ("Total cost %", True, "0.00", None), "fx_status": ("FX status", False, None, None),
        "is_headline": ("Is headline", True, None, None), "is_comparable": ("Is comparable", True, None, None),
        "is_real_200": ("Is real US$200", True, None, None)}),
    "provider_market": ("Provider Market", "Grain: quarter, corridor, amount, provider. Cheapest offer and ranks.", {
        "period_key": ("Period key", True, None, None), "corridor_key": ("Corridor key", True, None, None),
        "sending_iso3": ("Sending ISO3", True, None, None), "receiving_iso3": ("Receiving ISO3", True, None, None),
        "provider_key": ("Provider key", True, None, None), "amount_usd": ("Amount US$", True, "0", None),
        "provider_count": ("Provider count", True, "0", None), "best_total_cost_pct": ("Best cost %", True, "0.00", None),
        "lowest_fee_pct": ("Lowest fee %", True, "0.00", None), "best_offer_fx_margin_pct": ("Best offer FX margin %", True, "0.00", None),
        "premium_to_median_pts": ("Premium to median pts", True, "0.00", None), "premium_to_lowest_pts": ("Premium to lowest pts", True, "0.00", None),
        "rank_on_fee": ("Rank on fee", True, "0", None), "rank_on_total": ("Rank on total", True, "0", None),
        "places_lost_after_fx": ("Places lost after FX", True, "0", None), "is_cheapest": ("Is cheapest", True, None, None),
        "is_top_three": ("Is top three", True, None, None), "has_conversion": ("Has conversion", True, None, None),
        "rolling_8_stddev_pts": ("Rolling volatility pts", True, "0.00", None)}),
    "corridor_quarter": ("Corridor Quarter", "Grain: quarter, corridor, amount.", {
        "period_key": ("Period key", True, None, None), "corridor_key": ("Corridor key", True, None, None),
        "sending_iso3": ("Sending ISO3", True, None, None), "receiving_iso3": ("Receiving ISO3", True, None, None),
        "amount_usd": ("Amount US$", True, "0", None), "service_count": ("Service count", True, "0", None),
        "provider_count": ("Provider count", True, "0", None), "avg_total_cost_pct": ("Average cost %", True, "0.00", None), "avg_fee_pct": ("Average fee %", True, "0.00", None), "avg_fx_margin_pct": ("Average FX margin %", True, "0.00", None),
        "median_provider_cost_pct": ("Median provider cost %", True, "0.00", None), "best_three_cost_pct": ("Best three cost %", True, "0.00", None),
        "customer_gap_pts": ("Customer gap pts", True, "0.00", None), "iqr_total_cost_pts": ("Interquartile range pts", True, "0.00", None),
        "moving_avg_4_pct": ("Four quarter average %", True, "0.00", None), "is_rankable": ("Is rankable", True, None, None),
        "amount_real_usd": ("Real amount US$", True, "0", None)}),
    "opportunity": ("Opportunity", "Grain: eligible corridor and strategy. Screening scores under hypothetical weights.", {
        "corridor_key": ("Corridor key", True, None, None), "sending_iso3": ("Sending ISO3", True, None, None),
        "receiving_iso3": ("Receiving ISO3", True, None, None), "scenario": ("Strategy key", True, None, None),
        "opportunity_score": ("Score", True, "0.0", None), "scenario_rank": ("Rank", True, "0", None),
        "score_cost_level": ("Score cost", True, "0", None), "score_persistence": ("Score persistence", True, "0", None),
        "score_customer_gap": ("Score saving", True, "0", None), "score_low_competition": ("Score competition", True, "0", None),
        "score_market_size": ("Score market size", True, "0", None), "cost_level_pct": ("Cost level %", True, "0.00", None),
        "best_three_cost_pct": ("Best three cost %", True, "0.00", None), "customer_gap_pts": ("Customer gap pts", True, "0.00", None),
        "provider_count": ("Provider count", True, "0.0", None), "persistence_share": ("Persistence share", True, "0%", None),
        "compliance_route": ("Compliance route", False, None, None), "random_weight_top20_share": ("Random weight top 20 share", True, "0%", None),
        "verdict": ("Verdict", False, None, None), "route": ("Route to market", False, None, None),
        "rank_on_cost_alone": ("Cost rank", True, "0", None)}),
    "backtest": ("Backtest", "Grain: ranking rule and starting year. Top 20 corridors picked then, checked four surveys later.", {
        "rule": ("Ranking rule", False, None, None), "start_year": ("Starting year", False, "0", None), "held_back": ("Held back", False, None, None),
        "measured": ("Corridors measured", True, "#,0", None), "still_open": ("Corridors still open", True, "#,0", None)}),
    "same_service": ("Same Service", "Grain: quarter and basis. Change in the cost of US$200 since 2016 Q2.", {
        "period_key": ("Period key", True, None, None), "basis": ("Basis", False, None, None), "change_pts": ("Change pts", True, "0.00", None)}),
    "provider_shift": ("Provider Shift", "Grain: provider. Only corridors where it was surveyed in 2017 and in the latest four surveys.", {
        "provider": ("Provider name", False, None, None), "matched": ("Matched corridors count", True, "0", None),
        "gap_before": ("Gap before", True, "0.00", None), "gap_now": ("Gap now", True, "0.00", None),
        "price_change": ("Price change", True, "0.00", None), "market_change": ("Market change", True, "0.00", None)}),
    "quality_check": ("Quality Check", "Grain: quarter and check.", {
        "period_key": ("Period key", True, None, None), "check_name": ("Check", False, None, None),
        "dimension": ("Quality dimension", False, None, None), "rows_flagged": ("Rows flagged count", True, "#,0", None),
        "rows_tested": ("Rows tested count", True, "#,0", None)}),
    "published_check": ("Published Check", "World Bank report figures rebuilt from source rows.", {
        "metric": ("Figure type", False, None, None), "segment": ("Segment", False, None, None), "period_label": ("Report quarter", False, None, None),
        "amount_usd": ("Report amount US$", False, "0", None), "published_pct": ("Published %", False, "0.00", None),
        "rebuilt_pct": ("Rebuilt %", False, "0.00", None), "difference_pts": ("Difference pts", False, "0.00", None), "status": ("Status", False, None, None)}),
}  # fmt: skip

RELATIONSHIPS = [
    (fact, column, dimension, key)
    for fact in ("Prices", "Provider Market", "Corridor Quarter", "Opportunity")
    for column, dimension, key in (
        ("Corridor key", "Corridor", "Corridor key"),
        ("Sending ISO3", "Sending Country", "Sending key"),
        ("Receiving ISO3", "Receiving Country", "Receiving key"),
    )
]
RELATIONSHIPS += [
    (fact, column, dimension, key)
    for fact in ("Prices", "Provider Market", "Corridor Quarter")
    for column, dimension, key in (
        ("Period key", "Period", "Period key"),
        ("Amount US$", "Amount", "Amount US$"),
    )
]
RELATIONSHIPS += [
    ("Prices", "Provider key", "Provider", "Provider key"),
    ("Provider Market", "Provider key", "Provider", "Provider key"),
    ("Prices", "Provider type id", "Provider Type", "Provider type id"),
    ("Prices", "Service id", "Service", "Service id"),
    ("Quality Check", "Period key", "Period", "Period key"),
    ("Same Service", "Period key", "Period", "Period key"),
    ("Opportunity", "Strategy key", "Strategy", "Strategy"),
]

# What-if inputs: table -> (start, end, step, default, format, value measure)
PARAMETERS = {
    "Fee US$": (0, 15, 0.25, 2, r"\U\S$0.00", "Fee US$ value"),
    "FX margin %": (0, 6, 0.1, 1.5, '0.0"%"', "FX margin % value"),
    "Processing cost US$": (0, 10, 0.25, 1.5, r"\U\S$0.00", "Processing cost US$ value"),
    "Variable cost %": (0, 3, 0.05, 0.5, '0.00"%"', "Variable cost % value"),
    "Fixed cost US$": (0, 500000, 5000, 60000, r"\U\S$#,0", "Fixed cost US$ value"),
    "Monthly transfers": (0, 200000, 1000, 30000, "#,0", "Monthly transfers value"),
}
TYPES = {"string": "string", "bool": "boolean", "double": "double", "int32": "int64", "int64": "int64", "date32[day]": "dateTime"}  # fmt: skip


def tag(*parts: str) -> str:
    return str(uuid.uuid5(NAMESPACE, "|".join(parts)))


def q(name: str) -> str:
    return name if name.replace("_", "").isalnum() and name[0].isalpha() else f"'{name}'"


def indent(text: str, tabs: int) -> str:
    return "\n".join("\t" * tabs + line if line.strip() else "" for line in text.split("\n"))


def imported(file: str) -> str:
    table, description, columns = TABLES[file]
    schema = {f.name: str(f.type) for f in pq.read_schema(DATA / f"{file}.parquet")}
    if list(schema) != list(columns):
        raise SystemExit(f"{file}: columns {list(schema)} do not match the model definition")
    lines = [f"/// {description}", f"table {q(table)}", f"\tlineageTag: {tag(table)}", ""]
    for source, (name, hidden, fmt, sort) in columns.items():
        kind = TYPES[schema[source]]
        lines += [f"\tcolumn {q(name)}", f"\t\tdataType: {kind}"]
        if hidden:
            lines.append("\t\tisHidden")
        if (file, source) in {("period", "period_key"), ("amount", "amount_usd")}:
            lines.append("\t\tisKey")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [
            f"\t\tlineageTag: {tag(table, name)}",
            "\t\tsummarizeBy: none",
            f"\t\tsourceColumn: {source}",
        ]
        if sort:
            lines.append(f"\t\tsortByColumn: {q(sort)}")
        lines += ["", "\t\tannotation SummarizationSetBy = User", ""]
    lines += [
        f"\tpartition {q(table)} = m", "\t\tmode: import", "\t\tsource =",
        "\t\t\t\tlet", f'\t\t\t\t    Source = Parquet.Document(File.Contents(DataFolder & "{file}.parquet"))',
        "\t\t\t\tin", "\t\t\t\t    Source", "", "\tannotation PBI_ResultType = Table", "",
    ]  # fmt: skip
    return "\n".join(lines) + "\n"


def calculated(
    table: str, columns: list[tuple], expression: str, measures: str = "", hidden: bool = False
) -> str:
    """columns: (name, type, format, hidden, sort-by, extra lines)"""
    lines = [f"table {q(table)}"]
    if hidden:
        lines.append("\tisHidden")
    lines += [f"\tlineageTag: {tag(table)}", ""]
    if measures:
        lines.append(measures)
    for i, (name, kind, fmt, is_hidden, sort, extra) in enumerate(columns, start=1):
        lines += [f"\tcolumn {q(name)}", f"\t\tdataType: {kind}"]
        if is_hidden:
            lines.append("\t\tisHidden")
        if fmt:
            lines.append(f"\t\tformatString: {fmt}")
        lines += [f"\t\tlineageTag: {tag(table, name)}", "\t\tsummarizeBy: none",
                  f"\t\tsourceColumn: [{name if not extra else f'Value{i}'}]"]  # fmt: skip
        if sort:
            lines.append(f"\t\tsortByColumn: {q(sort)}")
        if extra:
            lines += ["", *extra]
        lines += ["", "\t\tannotation SummarizationSetBy = User", ""]
    lines += [
        f"\tpartition {q(table)} = calculated",
        "\t\tmode: import",
        "\t\tsource =",
        indent(expression, 4),
        "",
    ]
    return "\n".join(lines) + "\n"


def measure(name: str, folder: str, fmt: str | None, description: str, dax: str) -> str:
    lines = [f"\t/// {description}", f"\tmeasure {q(name)} =", indent(dax, 3)]
    if fmt:
        lines.append(f"\t\tformatString: {fmt}")
    lines += [f"\t\tdisplayFolder: {folder}", f"\t\tlineageTag: {tag('measure', name)}", ""]
    return "\n".join(lines)


def parameter(table: str) -> str:
    start, end, step, default, fmt, value = PARAMETERS[table]
    body = measure(value, "9 Scenario (assumptions)", fmt, f"Selected {table}. ASSUMPTION, default {default:,}.",
                   f"SELECTEDVALUE ( {q(table)}[{table}], {default} )")  # fmt: skip
    return calculated(
        table, [(table, "double", fmt, False, None, [])],
        f'SELECTCOLUMNS ( GENERATESERIES ( {start}, {end}, {step} ), "{table}", [Value] )', body,
    )  # fmt: skip


def field_parameter() -> str:
    fields = [
        ("Provider type", "'Provider Type'[Provider type]"), ("Receiving region", "'Receiving Country'[Receiving region]"),
        ("Sending region", "'Sending Country'[Sending region]"), ("Payment method", "'Service'[Payment method]"),
        ("Receiving method", "'Service'[Receiving method]"), ("Speed", "'Service'[Speed]"), ("Digital status", "'Service'[Digital status]"),
    ]  # fmt: skip
    rows = ",\n".join(
        f'\t("{label}", NAMEOF ( {ref} ), {i})' for i, (label, ref) in enumerate(fields)
    )
    group = ["\t\trelatedColumnDetails", "\t\t\tgroupByColumn: 'Compare by Fields'"]
    meta = ["\t\textendedProperty ParameterMetadata =", "\t\t\t\t{", '\t\t\t\t  "version": 3,', '\t\t\t\t  "kind": 2', "\t\t\t\t}"]  # fmt: skip
    return calculated(
        "Compare by",
        [("Compare by", "string", None, False, "Compare by Order", group),
         ("Compare by Fields", "string", None, True, "Compare by Order", meta),
         ("Compare by Order", "int64", "0", True, None, ["\t\tannotation Role = Order"])],
        "{\n" + rows + "\n}",
    )  # fmt: skip


def main() -> None:
    tables = {TABLES[f][0]: imported(f) for f in TABLES}
    tables["Key Measures"] = calculated(
        "Key Measures", [("Placeholder", "int64", "0", True, None, [])], 'ROW ( "Placeholder", 0 )',
        "\n".join(measure(*m) for m in MEASURES),
    )  # fmt: skip
    tables["Strategy"] = calculated(
        "Strategy", [("Strategy", "string", None, False, "Strategy order", []), ("Strategy order", "int64", "0", True, None, [])],
        'DATATABLE (\n\t"Strategy", STRING, "Strategy order", INTEGER,\n\t{ { "Evidence-led", 1 }, { "Customer affordability", 2 }, { "Competitive pricing", 3 }, { "Market expansion", 4 } }\n)',
    )  # fmt: skip
    tables["Minimum markets"] = calculated(
        "Minimum markets", [("Minimum markets", "int64", "0", False, None, [])],
        'DATATABLE ( "Minimum markets", INTEGER, { { 5 }, { 10 }, { 20 }, { 40 }, { 80 } } )',
    )  # fmt: skip
    tables["Volume axis"] = calculated(
        "Volume axis", [("Transfers", "int64", "#,0", False, None, [])],
        'SELECTCOLUMNS ( GENERATESERIES ( 0, 100000, 5000 ), "Transfers", [Value] )', hidden=True,
    )  # fmt: skip
    tables["Cost bridge"] = calculated(
        "Cost bridge", [("Step", "string", None, False, "Step order", []), ("Step order", "int64", "0", True, None, [])],
        'DATATABLE (\n\t"Step", STRING, "Step order", INTEGER,\n\t{ { "2011 Q1 cost", 1 }, { "Change in fees", 2 }, { "Change in FX margin", 3 } }\n)',
    )  # fmt: skip
    tables["Compare by"] = field_parameter()
    for name in PARAMETERS:
        tables[name] = parameter(name)

    definition = MODEL / "definition"
    (definition / "tables").mkdir(parents=True, exist_ok=True)
    for old in (definition / "tables").glob("*.tmdl"):
        old.unlink()
    for name, text in tables.items():
        (definition / "tables" / f"{name}.tmdl").write_text(text, encoding="utf-8", newline="\n")
    relationships = "\n".join(
        f"relationship {tag('relationship', *r)}\n\tfromColumn: {q(r[0])}.{q(r[1])}\n\ttoColumn: {q(r[2])}.{q(r[3])}\n"
        for r in RELATIONSHIPS
    )
    (definition / "relationships.tmdl").write_text(relationships, encoding="utf-8", newline="\n")
    (definition / "database.tmdl").write_text(
        "database\n\tcompatibilityLevel: 1567\n", encoding="utf-8", newline="\n"
    )
    (definition / "expressions.tmdl").write_text(
        "/// Folder that holds the exported Parquet files. Change it in Power Query > Manage Parameters. End it with a backslash.\n"
        'expression DataFolder = "C:\\payments\\powerbi\\data\\" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
        f"\tlineageTag: {tag('DataFolder')}\n\n\tannotation PBI_ResultType = Text\n", encoding="utf-8", newline="\n")  # fmt: skip
    # The same settings Desktop writes when it saves a project
    order = ",".join(f'"{name}"' for name in [*(TABLES[f][0] for f in TABLES), "DataFolder"])
    references = "\n".join(f"ref table {q(name)}" for name in tables)
    (definition / "model.tmdl").write_text(
        "model Model\n\tculture: en-GB\n\tdefaultPowerBIDataSourceVersion: powerBI_V3\n\tdiscourageImplicitMeasures\n"
        "\tsourceQueryCulture: en-GB\n\tdataAccessOptions\n\t\tlegacyRedirects\n\t\treturnErrorValuesAsNull\n\n"
        f"annotation __PBI_TimeIntelligenceEnabled = 0\n\nannotation PBI_QueryOrder = [{order}]\n\n"
        f"{references}\n", encoding="utf-8", newline="\n")  # fmt: skip
    (MODEL / "definition.pbism").write_text(
        '{\n  "version": "4.2",\n  "settings": {}\n}\n', encoding="utf-8", newline="\n"
    )
    # One table at a time. Loading in parallel made the first refresh after opening fail now and then
    # with "a cyclic reference was encountered during evaluation"
    settings = MODEL / ".pbi" / "editorSettings.json"
    settings.parent.mkdir(exist_ok=True)
    settings.write_text(
        '{\n  "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/semanticModel/editorSettings/1.0.0/schema.json",\n'
        '  "autodetectRelationships": false,\n  "parallelQueryLoading": false,\n  "typeDetectionEnabled": false,\n  "relationshipImportEnabled": false\n}\n',
        encoding="utf-8", newline="\n")  # fmt: skip
    catalogue = ["# DAX measure catalogue", "", f"{len(MEASURES) + len(PARAMETERS)} explicit measures. Generated from `powerbi/build/measures.py`.", "",
                 "Snapshot measures use the latest quarter in the selection and default to US$200, so quarters and amounts are never mixed."]  # fmt: skip
    folder = None
    for name, group, _fmt, description, dax in sorted(
        MEASURES,
        key=lambda m: (m[1][0].isalpha(), int(m[1].split()[0]) if m[1][0].isdigit() else 0, m[1]),
    ):
        if group != folder:
            catalogue += ["", f"## {group}"]
            folder = group
        catalogue += [
            "",
            f"**{name}**: {description}",
            "",
            "```dax",
            dax.replace("\t", "    "),
            "```",
        ]
    (ROOT.parent / "docs" / "dax_measures.md").write_text(
        "\n".join(catalogue) + "\n", encoding="utf-8", newline="\n"
    )
    print(
        f"{len(tables)} tables, {len(RELATIONSHIPS)} relationships, {len(MEASURES) + len(PARAMETERS)} measures"
    )


if __name__ == "__main__":
    main()
