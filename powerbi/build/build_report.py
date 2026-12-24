"""Write the report pages (PBIR) for Power BI Desktop. Layout, fields and text live here as code.

Every file is checked against Microsoft's published PBIR schemas in tests when they are available.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pandas as pd

from payments_pricing.config import HEADLINE_LABEL
from payments_pricing.design import (
    AMBER,
    AMBER_SOFT,
    AMBER_TEXT,
    BLUE_GREY,
    FEE,
    FX,
    GERMANY,
    GREY,
    MUTED,
    OTHERS,
    TEXT,
    UK,
)
from payments_pricing.design import NAVY as INK

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "GlobalPaymentsFX.Report"
RESULTS = ROOT.parent / "reports" / "results"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"
M = "Key Measures"
LATEST, AMOUNT = HEADLINE_LABEL, "US$200"


# ---------------------------------------------------------------- expressions
def lit(value):
    if isinstance(value, bool):
        text = "true" if value else "false"
    elif isinstance(value, int):
        text = f"{value}L"
    elif isinstance(value, float):
        text = f"{value:g}D"
    else:
        text = "'" + value.replace("'", "''") + "'"
    return {"expr": {"Literal": {"Value": text}}}


def colour(value):
    return {"solid": {"color": lit(value)}}


def ref(table, name, kind="Column", source=None):
    where = {"Source": source} if source else {"Entity": table}
    return {kind: {"Expression": {"SourceRef": where}, "Property": name}}


def c(table, name, label=None):
    return {"table": table, "name": name, "kind": "Column", "label": label}


def m(name, label=None, colour_=None):
    return {"table": M, "name": name, "kind": "Measure", "label": label, "colour": colour_}


def projection(field):
    out = {
        "field": ref(field["table"], field["name"], field["kind"]),
        "queryRef": f"{field['table']}.{field['name']}",
        "nativeQueryRef": field["label"] or field["name"],
    }
    if field["label"]:
        out["displayName"] = field["label"]
    return out


def objects(**groups):
    """objects(legend={"show": True}) -> PBIR formatting objects. A list passes through unchanged."""
    out = {}
    for name, properties in groups.items():
        if isinstance(properties, list):
            out[name] = properties
        else:
            out[name] = [
                {
                    "properties": {
                        k: v if isinstance(v, dict) else lit(v) for k, v in properties.items()
                    }
                }
            ]
    return out


# ---------------------------------------------------------------- filters
def measure_filter(name, measure, comparison, value):
    kinds = {"=": 0, ">": 1, ">=": 2, "<": 3, "<=": 4}
    return {
        "name": name, "field": ref(M, measure, "Measure"), "type": "Advanced",
        "filter": {"Version": 2, "From": [{"Name": "k", "Entity": M, "Type": 0}], "Where": [{"Condition": {"Comparison": {
            "ComparisonKind": kinds[comparison], "Left": ref(M, measure, "Measure", "k"), "Right": lit(value)["expr"]}}}]},
    }  # fmt: skip


def in_filter(name, table, column, values):
    return {
        "name": name, "field": ref(table, column), "type": "Categorical",
        "filter": {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}], "Where": [{"Condition": {"In": {
            "Expressions": [ref(table, column, "Column", "t")], "Values": [[lit(v)["expr"]] for v in values]}}}]},
    }  # fmt: skip


def top_filter(name, table, column, measure, count):
    query = {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}, {"Name": "k", "Entity": M, "Type": 0}],
             "Select": [{**ref(table, column, "Column", "t"), "Name": "field"}],
             "OrderBy": [{"Direction": 2, "Expression": ref(M, measure, "Measure", "k")}], "Top": count}  # fmt: skip
    return {
        "name": name, "field": ref(table, column), "type": "TopN",
        "filter": {"Version": 2, "From": [{"Name": "subquery", "Expression": {"Subquery": {"Query": query}}, "Type": 2}, {"Name": "t", "Entity": table, "Type": 0}],
                   "Where": [{"Condition": {"In": {"Expressions": [ref(table, column, "Column", "t")], "Table": {"SourceRef": {"Source": "subquery"}}}}}]},
    }  # fmt: skip


def gradient(measure, low, high, limits=None):
    """Background shading for one measure in a table or matrix."""
    stop = lambda value: {"color": {"Literal": {"Value": f"'{value}'"}}}  # noqa: E731
    rule = {"linearGradient2": {"min": stop(low), "max": stop(high), "nullColoringStrategy": {"strategy": {"Literal": {"Value": "'noColor'"}}}}}  # fmt: skip
    if limits:
        for end, value in zip(("min", "max"), limits, strict=True):
            rule["linearGradient2"][end]["value"] = lit(float(value))["expr"]
    return {
        "properties": {"backColor": {"solid": {"color": {"expr": {"FillRule": {"Input": ref(M, measure, "Measure"), "FillRule": rule}}}}}},
        "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{M}.{measure}"},
    }  # fmt: skip


def by_value(table, column, colours):
    """Fix a colour to a value, so a series keeps it whatever else is shown."""
    return [
        {"properties": {"fill": colour(shade)}, "selector": {"data": [{"scopeId": {"Comparison": {
            "ComparisonKind": 0, "Left": ref(table, column), "Right": lit(value)["expr"]}}}]}}
        for value, shade in colours.items()
    ]  # fmt: skip


# ---------------------------------------------------------------- visuals
class Page:
    def __init__(
        self, name, tab, title, width=1280, height=720, kind=None, hidden=False, drill=None
    ):
        self.name, self.tab, self.title, self.size = name, tab, title, (width, height)
        self.kind, self.hidden, self.drill = kind, hidden, drill
        self.visuals, self.interactions = {}, []

    def add(
        self,
        name,
        kind,
        box,
        roles=None,
        title=None,
        sort=None,
        filters=None,
        obj=None,
        container=None,
        alt=None,
        extra=None,
        sync=None,
        subtitle=None,
        widths=None,
    ):
        x, y, w, h = box
        visual = {"visualType": kind}
        if roles:
            state = {
                role: {"projections": [projection(f) for f in fields]}
                for role, fields in roles.items()
            }
            for role in ("Category", "Rows", "Values"):
                if role in state and kind not in ("tableEx", "card"):
                    for p in state[role]["projections"][:1]:
                        p["active"] = True
            visual["query"] = {"queryState": state}
            if sort:
                field, direction = sort
                visual["query"]["sortDefinition"] = {"sort": [{"field": ref(field["table"], field["name"], field["kind"]), "direction": direction}], "isDefaultSort": False}  # fmt: skip
        shown = obj or {}
        if widths:
            fixed = [{"properties": {"value": lit(float(w))}, "selector": {"metadata": f"{f['table']}.{f['name']}"}} for f, w in zip(roles["Values"], widths, strict=False)]  # fmt: skip
            shown = {
                **shown,
                "columnWidth": fixed,
                "columnHeaders": [
                    {"properties": {"autoSizeColumnWidth": lit(False), "wordWrap": lit(True)}}
                ],
            }
        coloured = [f for fields in (roles or {}).values() for f in fields if f.get("colour")]
        if coloured:
            shown = {**shown, "dataPoint": [{"properties": {"fill": colour(f["colour"])}, "selector": {"metadata": f"{f['table']}.{f['name']}"}} for f in coloured]}  # fmt: skip
        if shown:
            visual["objects"] = shown
        frame = dict(container or {})
        if title:
            frame["title"] = [{"properties": {"show": lit(True), "text": lit(title)}}]
        elif "title" not in frame:
            frame["title"] = [{"properties": {"show": lit(False)}}]
        if subtitle:
            frame["subTitle"] = [{"properties": {"show": lit(True), "text": lit(subtitle), "fontSize": lit(10.0), "fontColor": colour(MUTED)}}]  # fmt: skip
        if alt or title:
            frame["general"] = [{"properties": {"altText": lit(alt or title)}}]
        if "padding" not in frame:
            left, top = {"actionButton": (0, 0), "cardVisual": (8, 4), "textbox": (8, 4), "slicer": (6, 4)}.get(kind, (10, 6))  # fmt: skip
            frame["padding"] = [{"properties": {"left": lit(left), "right": lit(left), "top": lit(top), "bottom": lit(min(top, 4))}}]  # fmt: skip
        visual["visualContainerObjects"] = frame
        visual["drillFilterOtherVisuals"] = True
        if sync:
            visual["syncGroup"] = {"groupName": sync, "fieldChanges": True, "filterChanges": True}
        if extra:
            visual.update(extra)
        order = len(self.visuals)
        item = {"$schema": f"{SCHEMA}/visualContainer/2.1.0/schema.json", "name": f"{self.name}_{name}",
                "position": {"x": x, "y": y, "z": order * 1000, "height": h, "width": w, "tabOrder": order * 1000}, "visual": visual}  # fmt: skip
        if filters:
            item["filterConfig"] = {
                "filters": [{**f, "name": f"{self.name}_{name}_{f['name']}"} for f in filters]
            }
        self.visuals[name] = item

    def text(self, name, box, paragraphs, background=None, border=False, padding=None):
        """paragraphs: list of runs; a run is (text, size, bold, colour)."""
        body = [{"textRuns": [{"value": t, "textStyle": {"fontFamily": "Segoe UI Semibold" if bold else "Segoe UI", "fontSize": f"{size}pt", "color": col}} for t, size, bold, col in runs]} for runs in paragraphs]  # fmt: skip
        box_style = {"background": [{"properties": {"show": lit(bool(background)), **({"color": colour(background)} if background else {})}}],
                     "border": [{"properties": {"show": lit(border), "color": colour("#DDE4EC")}}]}  # fmt: skip
        if padding is not None:
            box_style["padding"] = [{"properties": {k: lit(padding) for k in ("left", "right", "top", "bottom")}}]  # fmt: skip
        self.add(
            name,
            "textbox",
            box,
            obj={"general": [{"properties": {"paragraphs": body}}]},
            container=box_style,
            alt=paragraphs[0][0][0],
        )

    def kpis(self, name, box, items, size=24.0, ink=INK, background="#FFFFFF"):
        """One strip of figures. items: (measure, label). The label sits above its figure."""
        every = {"selector": {"id": "default"}}
        self.add(name, "cardVisual", box, {"Data": [m(measure, label) for measure, label in items]}, alt=", ".join(label for _, label in items),
                 obj={"layout": [{"properties": {"columnCount": lit(len(items)), "rowCount": lit(1), "cellPadding": lit(0), "style": lit("Cards"), "orientation": lit(0.0)}}],
                      "label": [{"properties": {"show": lit(True), "position": lit("aboveValue"), "fontSize": lit(10.0), "fontFamily": lit("Segoe UI"), "fontColor": colour(MUTED), "textWrap": lit(True)}, **every}],
                      "value": [{"properties": {"show": lit(True), "fontSize": lit(size), "fontFamily": lit("Segoe UI Semibold"), "fontColor": colour(ink), "labelDisplayUnits": lit(1.0)}, **every}],
                      "outline": [{"properties": {"show": lit(False)}, **every}], "fillCustom": [{"properties": {"show": lit(False)}, **every}], "divider": [{"properties": {"show": lit(False)}, **every}],
                      "padding": [{"properties": {"paddingUniform": lit(4)}, **every}]},
                 container={"background": [{"properties": {"show": lit(True), "color": colour(background)}}]})  # fmt: skip

    def sentence(self, name, box, measure, size=12.0, ink=INK, bold=True, background=None):
        """A measure that returns text, shown as a left-aligned sentence."""
        every = {"selector": {"id": "default"}}
        self.add(name, "cardVisual", box, {"Data": [m(measure)]}, alt=measure,
                 obj={"label": [{"properties": {"show": lit(False)}, **every}],
                      "value": [{"properties": {"show": lit(True), "fontSize": lit(size), "fontFamily": lit("Segoe UI Semibold" if bold else "Segoe UI"), "fontColor": colour(ink), "textWrap": lit(True)}, **every}],
                      "outline": [{"properties": {"show": lit(False)}, **every}], "fillCustom": [{"properties": {"show": lit(False)}, **every}],
                      "padding": [{"properties": {"paddingUniform": lit(0)}, **every}]},
                 container={"background": [{"properties": {"show": lit(bool(background)), **({"color": colour(background)} if background else {})}}]})  # fmt: skip

    def button(
        self, name, box, text, page, ink=INK, fill=None, bold=False, size=10.0, hover=None, alt=None
    ):
        """A page link. The current page is marked by fill and weight, not by colour alone."""
        each = {"selector": {"id": "default"}}
        face = [{"properties": {"show": lit(bool(fill or hover))}}]
        if fill:
            face.append(
                {"properties": {"fillColor": colour(fill), "transparency": lit(0.0)}, **each}
            )
        elif hover:
            face += [{"properties": {"fillColor": colour(hover), "transparency": lit(100.0)}, **each}, {"properties": {"fillColor": colour(hover), "transparency": lit(0.0)}, "selector": {"id": "hover"}}]  # fmt: skip
        self.add(name, "actionButton", box, alt=alt or f"Go to {text}",
                 obj={"text": [{"properties": {"show": lit(True)}}, {"properties": {"text": lit(text), "fontSize": lit(size), "fontFamily": lit("Segoe UI Semibold" if bold else "Segoe UI"), "fontColor": colour(ink)}, **each}],
                      "icon": [{"properties": {"show": lit(False)}, **each}], "outline": [{"properties": {"show": lit(False)}}], "fill": face},
                 container={"visualLink": [{"properties": {"show": lit(True), "type": lit("PageNavigation"), "navigationSection": lit(page)}}], "background": [{"properties": {"show": lit(False)}}]})  # fmt: skip

    def slicer(
        self, name, box, table, column, label, default=None, single=False, sync=None, required=False
    ):
        settings = {"data": {"mode": "Dropdown"}, "selection": {"singleSelect": single, "selectAllCheckboxEnabled": not single},
                    "header": {"show": True, "text": label}}  # fmt: skip
        if (
            required
        ):  # Always one value, so "Clear filters" cannot leave an assumption reading "All"
            settings["selection"]["strictSingleSelect"] = True
        obj = objects(**settings)
        if default is not None:
            condition = {"In": {"Expressions": [ref(table, column, "Column", "t")], "Values": [[lit(default)["expr"]]]}}  # fmt: skip
            obj["general"] = [{"properties": {"filter": {"filter": {"Version": 2, "From": [{"Name": "t", "Entity": table, "Type": 0}], "Where": [{"Condition": condition}]}}}}]  # fmt: skip
        self.add(
            name,
            "slicer",
            box,
            {"Values": [c(table, column)]},
            obj=obj,
            alt=f"Filter: {label}",
            sync=sync,
        )

    def ignore(self, source, *targets):
        for target in targets:
            self.interactions.append(
                {
                    "source": f"{self.name}_{source}",
                    "target": f"{self.name}_{target}",
                    "type": "NoFilter",
                }
            )

    def write(self, folder: Path):
        path = folder / self.name
        page = {"$schema": f"{SCHEMA}/page/2.0.0/schema.json", "name": self.name, "displayName": self.tab,
                "displayOption": "ActualSize" if self.kind == "Tooltip" else "FitToPage", "height": self.size[1], "width": self.size[0]}  # fmt: skip
        if self.drill:
            table, column = self.drill
            page["filterConfig"] = {"filters": [{"name": f"{self.name}_drill", "field": ref(table, column), "type": "Categorical", "howCreated": "Drillthrough"}]}  # fmt: skip
            page["pageBinding"] = {"name": f"{self.name}_binding", "type": "Drillthrough", "acceptsFilterContext": "None", "parameters": [
                {"name": f"{self.name}_parameter", "boundFilter": f"{self.name}_drill", "fieldExpr": ref(table, column)}]}  # fmt: skip
        if self.kind:
            page["type"] = self.kind
            if self.kind == "Tooltip":
                page["pageBinding"] = {
                    "name": f"{self.name}_binding",
                    "type": "Tooltip",
                    "parameters": [],
                }
        if self.hidden:
            page["visibility"] = "HiddenInViewMode"
        if self.interactions:
            page["visualInteractions"] = self.interactions
        dump(path / "page.json", page)
        for name, item in self.visuals.items():
            dump(path / "visuals" / f"{self.name}_{name}" / "visual.json", item)


def dump(path: Path, content) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(content, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )


# ---------------------------------------------------------------- shared furniture
PAGES = [("overview", "Overview"), ("corridors", "Corridors"), ("providers", "Providers"), ("true_cost", "True cost"), ("opportunities", "Opportunities"), ("evidence", "Evidence"), ("methodology", "Methods")]  # fmt: skip
WHITE, BAND_TEXT, BAND_HOVER = "#FFFFFF", "#D5DFEA", "#2A3B55"
AXIS = {
    "categoryAxis": {"showAxisTitle": False, "fontSize": 10.0, "maxMarginFactor": 55},
    "valueAxis": {"showAxisTitle": False, "fontSize": 10.0},
}
LEGEND = {"show": True, "position": "Top", "fontSize": 10.0, "showTitle": False}
BARS = objects(labels={"show": True, "fontSize": 10.0, "labelPosition": "OutsideEnd", "color": colour(INK)}, valueAxis={"show": False, "showAxisTitle": False, "gridlineShow": False},
               categoryAxis={"showAxisTitle": False, "fontSize": 10.0, "maxMarginFactor": 62, "preferredCategoryWidth": 18.0}, legend={"show": False})  # fmt: skip
STACK = objects(**{**AXIS, "valueAxis": {"show": False, "showAxisTitle": False, "gridlineShow": False}}, legend=LEGEND, labels={"show": True, "fontSize": 10.0}, totals={"show": True, "fontSize": 10.0, "color": colour(INK)})  # fmt: skip


def lines(**more):
    return objects(**{**AXIS, "legend": LEGEND, "lineStyles": {"strokeWidth": 2, "showMarker": False}, **more})  # fmt: skip


def dashed(shown, *measures):
    """Reference lines are dashed, so they differ from data by shape as well as colour."""
    extra = [{"properties": {"lineStyle": lit("dashed")}, "selector": {"metadata": f"{M}.{name}"}} for name in measures]  # fmt: skip
    return {**shown, "lineStyles": [*shown["lineStyles"], *extra]}


def run(text, size=10, bold=False, ink=TEXT):
    return (text, size, bold, ink)


def furniture(page: Page, filters=("quarter", "amount", "from", "to", "region", "type"), back=False, insight=None):  # fmt: skip
    """Title band with navigation, then filters, then the page's one-sentence reading."""
    page.text("band", (0, 0, 1280, 54), [[run(" ", 10, ink=INK)]], background=INK, padding=0)
    page.text("title", (18, 9, 432, 42), [[run(page.title, 17, True, WHITE)]], padding=0)
    if back:
        page.add("back", "actionButton", (1150, 11, 114, 32), alt="Back to the previous page",
                 obj={"text": [{"properties": {"show": lit(True)}}, {"properties": {"text": lit("Back"), "fontSize": lit(11.0), "fontFamily": lit("Segoe UI Semibold"), "fontColor": colour(INK)}, "selector": {"id": "default"}}],
                      "icon": [{"properties": {"show": lit(False)}, "selector": {"id": "default"}}], "outline": [{"properties": {"show": lit(False)}}],
                      "fill": [{"properties": {"show": lit(True)}}, {"properties": {"fillColor": colour(WHITE), "transparency": lit(0.0)}, "selector": {"id": "default"}}]},
                 container={"visualLink": [{"properties": {"show": lit(True), "type": lit("Back")}}], "background": [{"properties": {"show": lit(False)}}]})  # fmt: skip
    else:
        for i, (name, tab) in enumerate(PAGES):
            here = name == page.name
            page.button(f"nav_{name}", (452 + i * 117, 11, 111, 32), tab, name, INK if here else BAND_TEXT, WHITE if here else None, here, 10.5, BAND_HOVER)  # fmt: skip
    if filters:
        available = {
            "quarter": ("Period", "Quarter", "Quarter", LATEST, True), "amount": ("Amount", "Transfer amount", "Amount sent", AMOUNT, True),
            "from": ("Sending Country", "Sending country", "Sent from", None, False), "to": ("Receiving Country", "Receiving country", "Sent to", None, False),
            "region": ("Receiving Country", "Receiving region", "Receiving region", None, False), "type": ("Provider Type", "Provider type", "Provider type", None, False),
            "ptype": ("Provider", "Provider main type", "Provider type", None, False), "minimum": ("Minimum markets", "Minimum markets", "Minimum corridors", 20, True),
            "compare": ("Compare by", "Compare by", "Split the first chart by", None, True), "strategy": ("Strategy", "Strategy", "Strategy", "Evidence-led", True),
        }  # fmt: skip
        width = min((1248 - 110) / len(filters), 230)
        for i, key in enumerate(filters):
            table, column, label, default, single = available[key]
            local = key in ("compare", "strategy", "minimum")
            page.slicer(key, (16 + i * width, 62, width - 8, 60), table, column, label, default, single, sync=None if local else key)  # fmt: skip
        page.add("reset", "actionButton", (1154, 62, 110, 60), alt="Clear all filters",
                 obj={"text": [{"properties": {"show": lit(True)}}, {"properties": {"text": lit("Clear filters"), "fontSize": lit(10.0), "fontFamily": lit("Segoe UI Semibold"), "fontColor": colour(FEE)}, "selector": {"id": "default"}}], "icon": [{"properties": {"show": lit(False)}, "selector": {"id": "default"}}], "outline": [{"properties": {"show": lit(False)}}]},
                 container={"visualLink": [{"properties": {"show": lit(True), "type": lit("ClearAllSlicers")}}], "background": [{"properties": {"show": lit(True), "color": colour(WHITE)}}]})  # fmt: skip
    if insight:
        page.text(
            "reading_panel", (16, 126, 1248, 58), [[run(" ", 6)]], background=WHITE, padding=0
        )
        page.sentence("period", (20, 155, 1240, 33), "Title: period", 10.0, MUTED, bold=False)
        page.sentence("headline", (20, 123, 1240, 42), insight, 14.0)


def results(name):
    return json.loads((RESULTS / f"{name}.json").read_text(encoding="utf-8"))


def findings() -> list:
    """Dated findings read from the result files, so the text cannot drift from the numbers."""
    s = results("statistics")
    change = s["change_since_2011"]["all_matched_corridors"]
    digital, bank = (s["paired_comparisons"][k] for k in ("digital_minus_not_digital_at_200", "bank_minus_mto_at_200"))  # fmt: skip
    misled = results("facts")["fee_only"]["200"]
    items = [
        ("The lowest fee can cost more overall.", f"The lowest-fee provider cost more in {misled['affected']} of {misled['markets']} corridors ({misled['pct_markets_fee_misleads']:.1f}%) with at least four providers."),
        ("Fees fell. Exchange-rate margins did not.", f"In the {change['corridors']} corridors surveyed in both 2011 and 2025, cost fell {abs(change['change_pts']['total']):.1f} points, almost all of it fees."),
        ("Banks charge most.", f"In the same corridor, banks cost {bank['mean_gap_pts']:.1f} points more than money transfer operators. Digital transfers cost {abs(digital['mean_gap_pts']):.1f} points less than others."),
        ("Part of Africa's high cost is a survey effect.", "Inflation has shrunk some surveyed amounts, so fixed fees look larger than they are."),
    ]  # fmt: skip
    body = [[run("Key findings", 13, True, WHITE)], [run(f"{LATEST}, US$200. These do not change with the filters.", 10, ink=BAND_TEXT)]]  # fmt: skip
    for head, text in items:
        body += [
            [run(" ", 5, ink=INK)],
            [run(head, 12, True, WHITE)],
            [run(text, 10.5, ink=BAND_TEXT)],
        ]
    return body


def notes(page, y, texts, left=16, width=1248, height=40):
    """One explanation under each figure of a strip."""
    step = width / len(texts)
    for i, text in enumerate(texts):
        page.text(f"note{i}_{left}", (left + i * step, y, step, height), [[run(text, 10, ink=MUTED)]], background=WHITE)  # fmt: skip


# ---------------------------------------------------------------- pages
def overview() -> Page:
    p = Page("overview", "Overview", "Executive overview")
    furniture(p, insight="Title: headline")
    p.kpis("benchmarks", (16, 190, 824, 68), [("Average cost %", "Average cost"), ("Median cost %", "Median cost"), ("Like-for-like cost %", "Like-for-like cost"), ("SDG target %", "UN target")], 23.0)  # fmt: skip
    notes(p, 256, ["Every surveyed service counted once. The published basis.", "Half of services cost less than this.", "Only amounts still worth about US$200 today.", "Goal for the global average by 2030."], 16, 824, 44)  # fmt: skip
    p.kpis("drivers", (852, 190, 412, 68), [("FX share of cost", "Exchange rate's share"), ("Change since 2011 (pts)", "Change since 2011 Q1")], 23.0)  # fmt: skip
    notes(p, 256, ["Part of the average cost not shown as a fee.", "Points, all surveyed services."], 852, 412, 44)  # fmt: skip
    p.add("trend", "lineChart", (16, 308, 406, 196), {"Category": [c("Period", "Quarter start")], "Y": [m("Average cost %", "Average", INK), m("Median cost %", "Median", FEE), m("SDG target %", "UN target", GREY)]},
          title="Cost has fallen, but not to the 3% target", sort=(c("Period", "Quarter start"), "Ascending"), obj=dashed(lines(), "SDG target %"))  # fmt: skip
    p.add("by_region", "clusteredBarChart", (434, 308, 406, 196), {"Category": [c("Receiving Country", "Receiving region")], "Y": [m("Average cost %", None, FEE)]},
          title="Average cost by receiving region", sort=(m("Average cost %"), "Descending"), obj=BARS)  # fmt: skip
    p.text("findings", (852, 308, 412, 400), findings(), background=INK, padding=14)
    p.add("parts", "barChart", (16, 512, 406, 196), {"Category": [c("Provider Type", "Provider type")], "Y": [m("Average fee %", "Fee", FEE), m("Average FX margin %", "FX margin", FX)]},
          title="Cost by type, % (partnerships separate)", sort=(m("Average fee %"), "Descending"), obj=STACK)  # fmt: skip
    p.add("priorities", "tableEx", (434, 512, 406, 196), {"Values": [c("Corridor", "Corridor"), m("Opportunity rank", "Rank"), m("Opportunity cost level %", "Typical provider"), m("Opportunity best three %", "Three cheapest")]},
          title="First corridors to investigate (US$200, four surveys)", sort=(m("Opportunity rank"), "Ascending"), filters=[measure_filter("top", "Opportunity rank", "<=", 5)], widths=[170, 46, 78, 78], obj=objects(total={"totals": False}))  # fmt: skip
    p.ignore("quarter", "trend")
    return p


FOCUS = {"United Kingdom": UK, "Germany": GERMANY, "Other": OTHERS}


def corridors() -> Page:
    p = Page("corridors", "Corridors", "Corridors and geography")
    furniture(p, ("quarter", "amount", "from", "to", "region"), insight="Title: corridors")
    for name, title, order, box in (("expensive", "Ten most expensive corridors", "Comparable corridor cost %", (16, 190, 400, 264)),
                                    ("cheapest", "Ten cheapest corridors", "Cheapness order", (428, 190, 400, 264))):  # fmt: skip
        p.add(name, "clusteredBarChart", box, {"Category": [c("Corridor", "Corridor")], "Y": [m("Comparable corridor cost %", None, FEE)]}, title=title, sort=(m("Comparable corridor cost %"), "Descending" if name == "expensive" else "Ascending"),
              filters=[top_filter("top", "Corridor", "Corridor", order, 10)], obj=BARS)  # fmt: skip
    series = by_value("Corridor", "Focus market", FOCUS)
    p.add("focus", "lineChart", (840, 190, 424, 264), {"Category": [c("Period", "Quarter start")], "Series": [c("Corridor", "Focus market")], "Y": [m("Corridor average cost %")]},
          title="UK, Germany and other senders since 2011", sort=(c("Period", "Quarter start"), "Ascending"), obj=lines(dataPoint=series))  # fmt: skip
    p.add("heat", "pivotTable", (16, 460, 726, 248), {"Rows": [c("Sending Country", "Sending region")], "Columns": [c("Receiving Country", "Receiving region")], "Values": [m("Average cost %", "Cost")]},
          title="Average cost by sending region (rows) and receiving region (columns)", widths=[83], obj={**objects(subTotals={"rowSubtotals": False, "columnSubtotals": False}, grid={"rowPadding": 1}), "values": [gradient("Average cost %", "#FFFFFF", "#8FB3DA", (3, 12))]})  # fmt: skip
    p.add("markets", "tableEx", (754, 460, 510, 154), {"Values": [c("Corridor", "Focus market", "Sent from"), m("Corridors"), m("Corridor average cost %", "Average cost"), m("Corridor average fee %", "Fee"), m("Corridor average FX margin %", "FX margin"), m("Typical provider cost %", "Typical provider"), m("Best three providers cost %", "Three cheapest")]},
          title="UK and Germany at a glance (each corridor counts once)", sort=(m("Corridor average cost %"), "Ascending"), widths=[116, 70, 60, 50, 58, 66, 66], obj=objects(total={"totals": False}))  # fmt: skip
    p.text("basis", (754, 622, 510, 44), [[run("Rankings include corridors with at least four providers, an amount still worth about US$200 and an undistorted exchange rate.", 10, ink=MUTED)]], background=WHITE)  # fmt: skip
    p.button(
        "open",
        (754, 674, 510, 34),
        "Open the full corridor table",
        "explorer",
        WHITE,
        FEE,
        True,
        11.0,
    )
    p.ignore("quarter", "focus")
    return p


def providers() -> Page:
    p = Page("providers", "Providers", "Providers and competitors")
    furniture(
        p, ("quarter", "amount", "from", "to", "ptype", "minimum"), insight="Title: providers"
    )
    enough = [measure_filter("enough", "Enough markets", "=", 1)]
    # Three questions, one provider order. Sorted by price in all three, so a row can be read across
    for name, measure, title, subtitle, x in (
        ("premium", "Premium to median (pts)", "Price: how cheap?", "Points against the median. Small gaps are not conclusive.", 16),
        ("coverage", "Markets observed", "Coverage: how widely surveyed?", "Corridors in the survey. Not market share.", 436),
        ("volatility", "Price volatility (pts)", "Stability: how steady is the price?", "Points of movement over eight surveys. Shorter is steadier.", 856),
    ):  # fmt: skip
        roles = {
            "Category": [c("Provider", "Provider")],
            "Y": [m(measure)],
        }
        if name != "premium":
            roles["Tooltips"] = [m("Premium to median (pts)", "Gap to median (pts)")]
        p.add(name, "clusteredBarChart", (x, 190, 408, 266), roles, title=title, subtitle=subtitle, sort=(m("Premium to median (pts)"), "Ascending"), filters=enough, obj={**BARS, "dataPoint": [{"properties": {"fill": colour(FEE if name == "premium" else GREY)}}]})  # fmt: skip
    p.add("table", "tableEx", (16, 462, 742, 246), {"Values": [c("Provider", "Provider"), m("Markets observed", "Corridors"), m("Premium to median (pts)", "Gap (pts)"), m("Cheapest in market", "Cheapest"), m("Top three in market", "Top three"), m("Average rank on fee", "Rank: fee"), m("Average rank on total cost", "Rank: total"), m("Places lost after FX", "Places lost"), m("Price volatility (pts)", "Volatility")]},
          title="Scorecard: each provider's cheapest offer against the median provider in the same corridor", sort=(m("Premium to median (pts)"), "Ascending"), filters=enough, widths=[112, 70, 66, 66, 70, 68, 80, 82, 70], obj=objects(total={"totals": False}, grid={"rowPadding": 0}))  # fmt: skip
    p.add("history", "lineChart", (770, 462, 494, 246), {"Category": [c("Period", "Quarter start")], "Series": [c("Provider", "Provider")], "Y": [m("Premium to median (pts)")]},
          title="Gap to the median provider since 2011 (pts)", subtitle="The five most widely surveyed providers. Zero is the median.", sort=(c("Period", "Quarter start"), "Ascending"),
          filters=[in_filter("five", "Provider", "Provider", ["Western Union", "MoneyGram", "Ria", "Remitly", "Wise"])],
          obj=lines(dataPoint=by_value("Provider", "Provider", {"Wise": AMBER, "Remitly": FX, "Western Union": INK, "MoneyGram": GERMANY, "Ria": OTHERS})))  # fmt: skip
    p.ignore("quarter", "history")
    return p


def populations() -> list:
    """Why the waterfall and the matched figure differ."""
    s = results("statistics")["change_since_2011"]["all_matched_corridors"]
    total = results("facts")["trend"]
    first, last = total[0]["average"], total[-1]["average"]
    sign = lambda v: f"{v:+.2f}".replace("-", "\u2212")  # noqa: E731
    parts = s["change_pts"]
    return [
        [run("Why the 2011 comparison has two answers", 12, True, INK)],
        [run("All surveyed services: ", 10.5, True), run(f"{first:.2f}% to {last:.2f}%, a change of {sign(last - first)} points. The chart on the left uses this basis. It includes corridors added later, so part of the change is in what was surveyed.", 10.5)],
        [run(" ", 4)],
        [run(f"The same {s['corridors']} corridors at both ends: ", 10.5, True), run(f"{s['average_2011q1']:.2f}% to {s['average_2025q3']:.2f}%, a change of {sign(parts['total'])} points (fee {sign(parts['fee'])}, FX margin {sign(parts['fx'])}). This is the fairer test.", 10.5)],
        [run("Either way, fees fell and the margin hardly moved.", 10.5, True, INK)],
    ]  # fmt: skip


def true_cost() -> Page:
    p = Page("true_cost", "True cost", "True cost and FX margin")
    furniture(p, ("quarter", "amount", "from", "to", "type", "compare"), insight="Title: true cost")
    p.kpis("money", (16, 190, 740, 68), [("Cost per transfer US$", "Total cost of an average transfer"), ("Fee per transfer US$", "Explicit fee"), ("FX cost per transfer US$", "Exchange-rate margin")], 23.0)  # fmt: skip
    notes(p, 256, ["Parts are rounded separately, so they may miss the total by US$0.01.", "Shown to the customer.", "Taken through a weaker rate than the interbank rate."], 16, 740, 44)  # fmt: skip
    p.kpis("traps", (768, 190, 496, 68), [("Markets where the lowest fee misleads", "Lowest fee is not the cheapest"), ("Low-fee services with a high margin", "Low fee, high margin")], 23.0)  # fmt: skip
    notes(p, 256, ["Share of corridors with four or more providers.", "Of services with a fee up to 1%, the share with a margin above 2%."], 768, 496, 44)  # fmt: skip
    p.add("compare_chart", "barChart", (16, 308, 408, 200), {"Category": [c("Provider Type", "Provider type")], "Y": [m("Average fee %", "Fee", FEE), m("Average FX margin %", "FX margin", FX)]},
          title="Fee and FX margin, % of amount sent", sort=(m("Average fee %"), "Descending"), obj=STACK)  # fmt: skip
    category = p.visuals["compare_chart"]["visual"]["query"]["queryState"]["Category"]
    category["fieldParameters"] = [
        {"parameterExpr": ref("Compare by", "Compare by"), "index": 0, "length": 1}
    ]
    p.add("bridge", "waterfallChart", (436, 308, 400, 200), {"Category": [c("Cost bridge", "Step")], "Y": [m("Cost bridge (pts)")]},
          title="Lower fees cut the cost since 2011", subtitle="All surveyed services, %", sort=(c("Cost bridge", "Step"), "Ascending"),
          obj=objects(labels={"show": True, "fontSize": 10.0}, legend={"show": False}, sentimentColors={"increaseFill": colour(GREY), "decreaseFill": colour(FEE), "totalFill": colour(INK)}, categoryAxis={"showAxisTitle": False, "fontSize": 10.0}, valueAxis={"show": False, "gridlineShow": False}))  # fmt: skip
    p.text("population", (848, 308, 416, 200), populations(), background=WHITE)
    p.add("history", "columnChart", (16, 514, 408, 194), {"Category": [c("Period", "Quarter start")], "Y": [m("Average fee %", "Fee", FEE), m("Average FX margin %", "FX margin", FX)]},
          title="Fee and FX margin by quarter, %", sort=(c("Period", "Quarter start"), "Ascending"), obj=objects(**AXIS, legend=LEGEND))  # fmt: skip
    p.add("amounts", "columnChart", (436, 514, 290, 194), {"Category": [c("Amount", "Transfer amount")], "Y": [m("Average fee %", "Fee", FEE), m("Average FX margin %", "FX margin", FX)]},
          title="Sending more dilutes only the fee, %", obj={k: v for k, v in STACK.items() if k != "totals"})  # fmt: skip
    p.add("relation", "barChart", (738, 514, 526, 194), {"Category": [c("Provider", "Provider")], "Y": [m("Average fee %", "Fee", FEE), m("Average FX margin %", "FX margin", FX)], "Tooltips": [m("Services priced")]},
          title="A low fee does not mean a low FX margin, %", sort=(m("Average fee %"), "Ascending"), filters=[top_filter("most", "Provider", "Provider", "Markets observed", 5)], obj=STACK)  # fmt: skip
    p.ignore("quarter", "history")
    p.ignore("amount", "amounts")
    p.ignore("compare", *[n for n in p.visuals if n not in ("compare", "compare_chart")])
    return p


SCORE_PARTS = ("Cost part of score", "Persistence part of score", "Saving part of score", "Competition part of score", "Market size part of score")  # fmt: skip


def ranking(p: Page, box, limit, title, subtitle=None) -> None:
    fields = [c("Corridor", "Corridor"), m("Opportunity rank", "Rank"), m("Rank on cost alone", "Rank on cost"), m("Opportunity cost level %", "Typical provider"), m("Opportunity best three %", "Three cheapest"), m("Opportunity score", "Score"), m("Cost part of score", "Cost"), m("Persistence part of score", "Persistence"), m("Saving part of score", "Saving gap"), m("Competition part of score", "Few providers"), m("Market size part of score", "Market size"), m("Holds under random weights", "Stays in top 20"), c("Opportunity", "Route to market", "Route"), c("Opportunity", "Compliance route", "Compliance")]  # fmt: skip
    p.add("ranking", "tableEx", box, {"Values": fields}, title=title, subtitle=subtitle, sort=(m("Opportunity rank"), "Ascending"), filters=[measure_filter("top", "Opportunity rank", "<=", limit)],
          widths=[226, 44, 62, 66, 68, 48, 44, 82, 54, 68, 54, 62, 184, 156], obj={**objects(total={"totals": False}, grid={"rowPadding": 1}), "values": [gradient(n, "#FFFFFF", "#B5CDE8", (0, 100)) for n in SCORE_PARTS]})  # fmt: skip


def opportunities() -> Page:
    p = Page("opportunities", "Opportunities", "Opportunities and scenarios")
    furniture(p, ("strategy", "amount", "from", "to", "region"), insight="Title: opportunities")
    p.text("tag_observed", (18, 190, 400, 22), [[run("OBSERVED PRICES", 10, True, FEE)]], padding=0)
    ranking(
        p,
        (16, 212, 1248, 190),
        5,
        "Corridors ranked for investigation under hypothetical weights (US$200, average of four surveys)",
        None,
    )
    p.button(
        "open", (1064, 187, 200, 24), "See the full ranking", "ranking", WHITE, FEE, True, 10.0
    )
    # Everything below rests on assumptions, so it sits on its own background with its own tag
    p.text("zone", (0, 408, 1280, 312), [[run(" ", 8)]], background=AMBER_SOFT)
    p.text(
        "tag_assumed",
        (18, 414, 390, 22),
        [[run("ILLUSTRATIVE ASSUMPTIONS", 10, True, AMBER_TEXT)]],
        padding=0,
    )
    p.text(
        "assume",
        (18, 434, 390, 28),
        [[run("Set a price and costs of your own", 12, True, INK)]],
        padding=0,
    )
    inputs = [("fee", "Fee US$", 2), ("fxm", "FX margin %", 1.5), ("proc", "Processing cost US$", 1.5), ("var", "Variable cost %", 0.5), ("fixed", "Fixed cost US$", 60000), ("vol", "Monthly transfers", 30000)]  # fmt: skip
    for i, (name, table, default) in enumerate(inputs):
        p.slicer(name, (16 + (i % 2) * 196, 466 + (i // 2) * 82, 188, 74), table, table, table, float(default), single=True, required=True)  # fmt: skip
    p.kpis("customer", (424, 416, 490, 68), [("Scenario price per transfer US$", "Scenario price"), ("Benchmark price US$", "Observed benchmark"), ("Scenario saving per transfer US$", "Potential saving")], 18.0)  # fmt: skip
    p.kpis("business", (922, 416, 342, 68), [("Contribution per transfer US$", "Contribution per transfer"), ("Operating contribution US$", "Contribution a month")], 18.0)  # fmt: skip
    p.text("benchmark_panel", (424, 486, 840, 50), [[run(" ", 6)]], background=WHITE, padding=0)
    p.sentence("benchmark", (428, 476, 832, 36), "Title: benchmark", 10.5, TEXT, bold=False)
    p.sentence("reading", (428, 503, 832, 36), "Title: scenario", 10.5, TEXT, bold=False)
    p.add("curve", "lineChart", (424, 540, 490, 168), {"Category": [c("Volume axis", "Transfers")], "Y": [m("Contribution by volume US$", None, AMBER)]},
          title="Operating contribution by transfers a month", sort=(c("Volume axis", "Transfers"), "Ascending"),
          obj=objects(categoryAxis={"showAxisTitle": False, "axisType": "Scalar", "fontSize": 10.0}, valueAxis={"showAxisTitle": False, "labelDisplayUnits": 1.0, "fontSize": 10.0}, legend={"show": False}))  # fmt: skip

    p.text("limits", (922, 540, 342, 168), [[run("Not known from this survey", 11, True, INK)]] + [[run("\u2022  " + t, 10)] for t in (
        "How many transfers each corridor carries", "Licences and compliance approval", "Payout partners, fraud and liquidity", "Whether a lower price brings more transfers")] + [[run(" ", 4)], [run("Benchmark here: four surveys (Germany to China 8.23%). The web version uses the latest one (8.51%).", 10, ink=MUTED)]], background=WHITE)  # fmt: skip
    return p


def evidence() -> Page:
    test = results("backtest")
    years = test["starting_points"]
    ahead = sum(y["rival"] > y["headline"] for y in years)
    rate = {r["rule"]: 100 * r["hit_rate"] for r in test["results"]["all"]}
    newest = rate["Latest survey's cost"]
    close = next(r for r in test["against_cost_alone"] if r["rule"] == "Customer affordability")
    low, high = (f"{100 * v:+.1f}".replace("-", "\u2212") for v in close["ci95"])
    p = Page("evidence", "Evidence", "Evidence and track record")
    furniture(p, ())
    p.text("answer", (16, 62, 1248, 38), [[run("Screen corridors on cost first. On ten past years, that simple rule did better than our weighted score.", 15, True, INK)]])  # fmt: skip
    for i, (name, rule, shade, text) in enumerate((("cost", "Cost alone", FEE, "Ranked on price only"), ("score", "Evidence-led", AMBER_TEXT, "Our weighted score"), ("chance", "Chance", GREY, "Corridors picked at random"))):  # fmt: skip
        p.text(f"big_{name}", (16 + i * 208, 104, 200, 100), [[run(f"{rate[rule]:.0f}%", 28, True, shade)], [run(rule, 11, True, INK)], [run(text, 10, ink=MUTED)]], background=WHITE)  # fmt: skip
    p.text("meaning", (640, 104, 624, 100), [
        [run("What the percentages mean", 12, True, INK)],
        [run("Each rule picked 20 corridors a year from 2015 to 2024, using only surveys dated up to then. The figure is the share ", 10), run("still open", 10, True), run(" four surveys later: still in the most expensive quarter of corridors, with a gap to the three cheapest providers at or above the middle corridor's. It does not test demand or profit.", 10)],
    ], background=WHITE)  # fmt: skip
    marked = by_value("Backtest", "Ranking rule", {"Evidence-led": AMBER, "Cost alone": FEE, "Chance": GREY})  # fmt: skip
    plain = BLUE_GREY
    rules = ["Cost alone", "Customer affordability", "Customer gap alone", "Evidence-led", "Equal weights", "Price spread alone", "Market expansion", "Chance"]  # fmt: skip
    p.add("rules", "clusteredBarChart", (16, 214, 408, 244), {"Category": [c("Backtest", "Ranking rule")], "Y": [m("Still open a year later")]},
          title="Still open a year later, by ranking rule", sort=(m("Still open a year later"), "Descending"),
          filters=[in_filter("rules", "Backtest", "Ranking rule", rules)], obj={**BARS, "dataPoint": [{"properties": {"fill": colour(plain)}}, *marked]})  # fmt: skip
    p.add("years", "lineChart", (436, 214, 408, 244), {"Category": [c("Backtest", "Starting year")], "Series": [c("Backtest", "Ranking rule")], "Y": [m("Still open a year later")]},
          title=f"Cost alone led the score in {ahead} of {len(years)} years", subtitle="By starting year", sort=(c("Backtest", "Starting year"), "Ascending"),
          filters=[in_filter("three", "Backtest", "Ranking rule", ["Cost alone", "Evidence-led", "Chance"])],
          obj=objects(**{**AXIS, "categoryAxis": {"showAxisTitle": False, "axisType": "Scalar", "fontSize": 10.0}, "valueAxis": {"showAxisTitle": False, "start": 0.0, "end": 1.0, "fontSize": 10.0}}, dataPoint=marked, legend=LEGEND, lineStyles={"strokeWidth": 2, "showMarker": True}))  # fmt: skip
    p.text("why", (856, 214, 408, 244), [
        [run(f"Why cost alone, when affordability scored {rate['Customer affordability']:.0f}%?", 12, True, INK)],
        [run("The gap is not statistically clear. ", 10.5, True), run(f"Unrounded: {rate['Customer affordability']:.1f}% and {rate['Cost alone']:.1f}%, so {100 * close['difference']:.1f} points. 95% interval {low} to {high}. The lists share {close['picks_in_common']} of 200 picks.", 10.5)],
        [run(" ", 4)],
        [run("It was the benchmark set in advance. ", 10.5, True), run("Choosing the winner afterwards would reward chance.", 10.5)],
        [run(" ", 4)],
        [run("It is simpler. ", 10.5, True), run("One observed price, and no weights to defend.", 10.5)],
        [run(" ", 4)],
        [run(f"Cost in the latest survey alone scored {newest:.1f}%, also not clearly different.", 10.5, ink=MUTED)],
    ], background=WHITE)  # fmt: skip
    p.add("same", "lineChart", (16, 468, 560, 240), {"Category": [c("Period", "Quarter start")], "Series": [c("Same Service", "Basis")], "Y": [m("Change since 2016 Q2 (pts)")]},
          title="Only a third of the fall since 2016 is the same services getting cheaper", subtitle="Change in average cost, points. The rest reflects which services are surveyed.", sort=(c("Period", "Quarter start"), "Ascending"),
          obj=lines(dataPoint=by_value("Same Service", "Basis", {"All surveyed services": GREY, "Same services only": FEE})))  # fmt: skip
    p.add("shift", "tableEx", (588, 468, 676, 240), {"Values": [c("Provider Shift", "Provider name", "Provider"), m("Matched corridors", "Same corridors"), m("Gap in 2017 (pts)", "Gap in 2017"), m("Gap now (pts)", "Gap now"), m("Own price change (pts)", "Own price"), m("Market price change (pts)", "Market price")]},
          title="Wise's lead shrank as the surveyed market became cheaper", subtitle="Points against the median provider, in corridors surveyed in both periods", sort=(m("Gap in 2017 (pts)"), "Ascending"), widths=[140, 110, 96, 84, 94, 104], obj=objects(total={"totals": False}))  # fmt: skip
    return p


def methodology() -> Page:
    p = Page("methodology", "Methods", "Methods and data quality")
    furniture(p, ("quarter",))
    H, T = lambda t: [run(t, 11, True, INK)], lambda t: [run(t, 10.5)]  # noqa: E731
    gap = [run(" ", 4)]
    p.text("published_head", (254, 62, 892, 60), [[run("50 of 52 ", 22, True, FEE), run("World Bank figures reproduced exactly from the source rows", 14, True, INK)]], background=WHITE)  # fmt: skip
    p.text("method", (16, 132, 364, 576), [
        H("Total cost"), T("Fee % + FX margin %, as a share of the amount sent."), gap,
        H("FX margin"), T("(Interbank rate \u2212 customer's rate) \u00f7 interbank rate. 0% often means nothing was converted, because the money was paid out in the same currency."), gap,
        H("Who is included"), T("The World Bank's basis: rate disclosed, total present, not sent from Russia."), gap,
        H("Like-for-like"), T("Local amounts were fixed in 2009, so 'US$200' may now be worth US$14. Like-for-like keeps amounts worth US$140 to US$260."), gap,
        H("Comparing providers"), T("Each provider counts once per corridor, through its cheapest offer, against the median provider there. Tables show its middle corridor."), gap,
        H("Quarters"), T("Each figure uses the latest quarter selected, unless its label says otherwise. 2025 Q2 was not collected."), gap,
        H("What this is not"), T("Quotes, not transactions. No volumes, customers, market shares or profits. Savings are potential."),
    ], background=WHITE)  # fmt: skip
    p.add("published", "tableEx", (392, 132, 412, 112), {"Values": [c("Published Check", "Segment"), c("Published Check", "Published %", "Published"), c("Published Check", "Rebuilt %", "Rebuilt")]}, title="The two that differ, both from 2025 Q1 (%)", sort=(c("Published Check", "Segment"), "Ascending"),
          filters=[in_filter("differs", "Published Check", "Status", ["Differs"])], widths=[230, 80, 70], obj=objects(total={"totals": False}))  # fmt: skip
    p.text("differences", (392, 240, 412, 176), [
        [run("Indonesia: ", 10.5, True, INK), run("the same report prints 32 figures for Indonesia and 31 match. Leaving out the 25 services from the United States gives exactly 5.57%, so they were possibly missed. That is a hypothesis.", 10.5)], gap,
        [run("Western Union and MoneyGram: ", 10.5, True, INK), run("unexplained. The published definition does not reproduce the index in most quarters. No recommendation uses either figure.", 10.5)],
    ], background=WHITE)  # fmt: skip
    p.button(
        "open",
        (392, 424, 412, 34),
        "See all 52 comparisons",
        "published_all",
        WHITE,
        FEE,
        True,
        11.0,
    )
    p.text("source", (392, 468, 412, 240), [
        H("How the numbers are checked"), T("Headline figures are calculated twice: in SQL, and again in Python from the original workbook. Advanced results are repeated by a second method. All agree."), gap,
        H("Source"), T("The World Bank, Remittance Prices Worldwide, available at http://remittanceprices.worldbank.org. Independent analysis. Not endorsed by the World Bank or any provider named."),
    ], background=WHITE)  # fmt: skip
    p.add("checks", "tableEx", (816, 132, 448, 326), {"Values": [c("Quality Check", "Check"), m("Rows flagged", "Flagged"), m("Share flagged", "Share")]}, title="Data quality checks", subtitle="Flagged prices stay in the data and are counted", sort=(m("Share flagged"), "Descending"), widths=[308, 62, 56], obj=objects(total={"totals": False}))  # fmt: skip
    p.add("drift", "lineChart", (816, 468, 448, 240), {"Category": [c("Period", "Quarter start")], "Y": [m("Share flagged", None, FEE)]}, title="Share of prices whose surveyed amount has drifted", sort=(c("Period", "Quarter start"), "Ascending"), filters=[in_filter("one", "Quality Check", "Check", ["Surveyed amount no longer near US$200/500"])], obj=lines(legend={"show": False}))  # fmt: skip
    p.ignore("quarter", "drift", "published")
    return p


# ---------------------------------------------------------------- full tables, opened from a button
def explorer() -> Page:
    p = Page("explorer", "All corridors", "All corridors", hidden=True)
    furniture(
        p, ("quarter", "amount", "from", "to", "region"), back=True, insight="Title: corridors"
    )
    p.add("table", "tableEx", (16, 184, 1248, 520), {"Values": [c("Corridor", "Corridor"), m("Average cost %", "Average cost"), m("Average fee %", "Fee"), m("Average FX margin %", "FX margin"), m("Price spread (pts)", "Price spread (pts)"), m("Providers observed", "Providers"), m("Typical provider cost %", "Typical provider"), m("Best three providers cost %", "Three cheapest"), m("Potential saving US$", "Potential saving"), m("Corridor cost rank", "Cost rank")]},
          title="Every corridor in the selection", subtitle="Right-click a corridor to see its history and providers. Use the menu at the top right of the table to export. A blank cost rank means the corridor is not comparable.", sort=(m("Average cost %"), "Descending"), widths=[290, 100, 90, 100, 120, 90, 110, 110, 120, 80], obj=objects(total={"totals": False}))  # fmt: skip
    return p


def full_ranking() -> Page:
    p = Page("ranking", "Full ranking", "Full opportunity ranking", hidden=True)
    furniture(p, ("strategy", "from", "to", "region"), back=True, insight="Title: opportunities")
    ranking(p, (16, 184, 1248, 520), 300, "Every scored corridor", "Shaded columns are percentiles among scored corridors, from 0 to 100. A high score is a reason to investigate, not proof of demand or profit.")  # fmt: skip
    return p


def published_all() -> Page:
    p = Page(
        "published_all",
        "All 52 comparisons",
        "Comparison with the World Bank",
        hidden=True,
    )
    furniture(p, (), back=True)
    p.kpis("counts", (16, 64, 500, 66), [("Published figures matched", "Match exactly"), ("Published figures tested", "Compared")], 24.0)  # fmt: skip
    p.text("how", (528, 64, 736, 66), [[run("Each figure printed in a World Bank report was rebuilt from the source rows and compared at two decimals. None was adjusted to fit.", 11)]], background=WHITE)  # fmt: skip
    p.add("published", "tableEx", (16, 140, 1248, 564), {"Values": [c("Published Check", "Figure type"), c("Published Check", "Segment"), c("Published Check", "Report quarter", "Quarter"), c("Published Check", "Report amount US$", "Amount US$"), c("Published Check", "Published %"), c("Published Check", "Rebuilt %"), c("Published Check", "Difference pts"), c("Published Check", "Status")]}, title="All comparisons", sort=(c("Published Check", "Status"), "Ascending"), widths=[250, 270, 100, 110, 110, 110, 120, 110], obj=objects(total={"totals": False}))  # fmt: skip
    return p


# ---------------------------------------------------------------- drill-through
def corridor_detail() -> Page:
    p = Page("corridor_detail", "Corridor detail", "Corridor detail", kind="Drillthrough", hidden=True, drill=("Corridor", "Corridor"))  # fmt: skip
    furniture(p, ("quarter", "amount"), back=True)
    p.sentence("name", (12, 120, 1256, 44), "Title: corridor", 16.0)
    p.kpis("figures", (16, 166, 1248, 70), [("Average cost %", "Average cost"), ("Typical provider cost %", "Typical provider"), ("Best three providers cost %", "Three cheapest"), ("Potential saving US$", "Potential saving per transfer"), ("Providers observed", "Providers"), ("Real value of amount US$", "Real value of the amount")], 24.0)  # fmt: skip
    p.add("history", "lineChart", (16, 246, 612, 226), {"Category": [c("Period", "Quarter start")], "Y": [m("Average cost %", "Average", INK), m("Best three providers cost %", "Three cheapest", FEE)]}, title="Cost over time, %", sort=(c("Period", "Quarter start"), "Ascending"), obj=lines())  # fmt: skip
    p.add("split", "barChart", (640, 246, 624, 458), {"Category": [c("Provider", "Provider")], "Y": [m("Average fee %", "Fee", FEE), m("Average FX margin %", "FX margin", FX)]}, title="Average fee and FX margin by provider, %", sort=(m("Average fee %"), "Ascending"), obj=STACK)  # fmt: skip
    p.add("methods", "tableEx", (16, 482, 612, 222), {"Values": [c("Service", "Payment method"), c("Service", "Receiving method"), c("Service", "Speed"), m("Average cost %", "Average cost"), m("Cheapest cost %", "Cheapest"), m("Services priced", "Services")]}, title="Cost by how the money is paid and received", sort=(m("Average cost %"), "Ascending"), obj=objects(total={"totals": False}))  # fmt: skip
    p.ignore("quarter", "history")
    return p


def provider_detail() -> Page:
    p = Page("provider_detail", "Provider detail", "Provider detail", kind="Drillthrough", hidden=True, drill=("Provider", "Provider"))  # fmt: skip
    furniture(p, ("quarter", "amount"), back=True)
    p.sentence("name", (12, 120, 1256, 44), "Title: provider", 16.0)
    p.kpis("figures", (16, 166, 1248, 70), [("Markets observed", "Corridors surveyed"), ("Premium to median (pts)", "Gap to median (pts)"), ("Cheapest in market", "Cheapest in corridor"), ("Top three in market", "Top three in corridor"), ("Places lost after FX", "Places lost after FX"), ("Price volatility (pts)", "Volatility (pts)")], 24.0)  # fmt: skip
    p.add("history", "lineChart", (16, 246, 612, 226), {"Category": [c("Period", "Quarter start")], "Y": [m("Premium to median (pts)", None, FEE)]}, title="Gap to the median provider over time (pts)", sort=(c("Period", "Quarter start"), "Ascending"), obj=lines(legend={"show": False}))  # fmt: skip
    p.add("parts", "columnChart", (16, 482, 612, 222), {"Category": [c("Period", "Quarter start")], "Y": [m("Average fee %", "Fee", FEE), m("Average FX margin %", "FX margin", FX)]}, title="Average fee and FX margin over time, %", sort=(c("Period", "Quarter start"), "Ascending"), obj=objects(**AXIS, legend=LEGEND))  # fmt: skip
    p.add("corridors", "tableEx", (640, 246, 624, 458), {"Values": [c("Corridor", "Corridor"), m("Provider cost %", "Cheapest offer"), m("Premium to median (pts)", "Gap to median"), m("Average rank on total cost", "Rank"), m("Providers observed", "Providers")]}, title="Corridor by corridor", sort=(m("Premium to median (pts)"), "Ascending"), filters=[measure_filter("seen", "Markets observed", ">=", 1)], widths=[250, 90, 90, 60, 76], obj=objects(total={"totals": False}))  # fmt: skip
    p.ignore("quarter", "history", "parts")
    return p


def tooltip() -> Page:
    p = Page("tip_cost", "Cost tooltip", "Cost tooltip", 320, 200, kind="Tooltip", hidden=True)
    p.add("values", "tableEx", (0, 0, 320, 80), {"Values": [m("Average cost %", "Cost"), m("Average fee %", "Fee"), m("Average FX margin %", "FX margin"), m("Services priced", "Services")]}, obj=objects(total={"totals": False}), alt="Cost breakdown")  # fmt: skip
    p.text("note", (0, 82, 320, 118), [[run("Cost = fee + FX margin, as a share of the amount sent.", 10)], [run("FX margin is the gap between the interbank rate and the rate the customer gets. Averages count every surveyed service once.", 10, ink=MUTED)]], background=WHITE)  # fmt: skip
    return p


def main() -> None:
    pages = [
        overview(),
        corridors(),
        providers(),
        true_cost(),
        opportunities(),
        evidence(),
        methodology(),
        explorer(),
        full_ranking(),
        published_all(),
        corridor_detail(),
        provider_detail(),
        tooltip(),
    ]
    # The cost tooltip page explains fee and FX margin wherever averages by region or type appear
    for page, name in ((pages[0], "by_region"), (pages[3], "compare_chart")):
        frame = page.visuals[name]["visual"]["visualContainerObjects"]
        frame["visualTooltip"] = [
            {"properties": {"show": lit(True), "type": lit("Canvas"), "section": lit("tip_cost")}}
        ]
    if REPORT.exists():
        shutil.rmtree(REPORT / "definition", ignore_errors=True)
    definition = REPORT / "definition"
    for page in pages:
        page.write(definition / "pages")
    dump(
        definition / "pages" / "pages.json",
        {
            "$schema": f"{SCHEMA}/pagesMetadata/1.0.0/schema.json",
            "pageOrder": [p.name for p in pages],
            "activePageName": "overview",
        },
    )
    dump(
        definition / "version.json",
        {"$schema": f"{SCHEMA}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"},
    )
    dump(definition / "report.json", {
        "$schema": f"{SCHEMA}/report/3.0.0/schema.json",
        "themeCollection": {"customTheme": {"name": "Payments.json", "reportVersionAtImport": {"visual": "2.1.0", "report": "3.0.0", "page": "2.0.0"}, "type": "RegisteredResources"}},
        "resourcePackages": [{"name": "RegisteredResources", "type": "RegisteredResources", "items": [{"name": "Payments.json", "path": "Payments.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized", "defaultDrillFilterOtherVisuals": True, "useEnhancedTooltips": True},
    })  # fmt: skip
    dump(
        REPORT / "definition.pbir",
        {
            "$schema": "https://developer.microsoft.com/json-schemas/fabric/item/report/definitionProperties/2.0.0/schema.json",
            "version": "4.0",
            "datasetReference": {"byPath": {"path": "../GlobalPaymentsFX.SemanticModel"}},
        },
    )
    dump(
        ROOT / "GlobalPaymentsFX.pbip",
        {
            "version": "1.0",
            "artifacts": [{"report": {"path": "GlobalPaymentsFX.Report"}}],
            "settings": {"enableAutoRecovery": True},
        },
    )
    theme = json.loads((Path(__file__).parent / "theme.json").read_text(encoding="utf-8"))
    dump(REPORT / "StaticResources" / "RegisteredResources" / "Payments.json", theme)
    corridors_ = pd.read_csv(RESULTS / "opportunity_shortlist.csv")
    print(
        f"{len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals; shortlist has {len(corridors_)} corridors"
    )


if __name__ == "__main__":
    main()
