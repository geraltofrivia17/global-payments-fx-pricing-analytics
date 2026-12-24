"""Static checks on the Power BI project: every field used exists, with no machine paths."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "powerbi"
MODEL = ROOT / "GlobalPaymentsFX.SemanticModel" / "definition"
REPORT = ROOT / "GlobalPaymentsFX.Report" / "definition"


def model_fields() -> dict[str, set[str]]:
    fields = {}
    for path in (MODEL / "tables").glob("*.tmdl"):
        found = re.findall(
            r"^\t(?:column|measure) (?:'([^']+)'|(\S+))", path.read_text("utf-8"), re.M
        )
        fields[path.stem] = {quoted or plain for quoted, plain in found}
    return fields


def walk(node):
    if isinstance(node, dict):
        for kind in ("Column", "Measure"):
            entity = node.get(kind, {}).get("Expression", {}).get("SourceRef", {}).get("Entity")
            if entity:
                yield entity, node[kind]["Property"]
        for value in node.values():
            yield from walk(value)
    elif isinstance(node, list):
        for value in node:
            yield from walk(value)


def test_every_report_field_exists_in_the_model():
    fields = model_fields()
    missing = {
        (path.parent.name, entity, name)
        for path in REPORT.rglob("*.json")
        for entity, name in walk(json.loads(path.read_text("utf-8")))
        if name not in fields.get(entity, set())
    }
    assert not missing


def test_every_dax_reference_exists():
    fields = model_fields()
    text = (MODEL / "tables" / "Key Measures.tmdl").read_text("utf-8")
    references = re.findall(r"'([A-Z][^'\n]*)'\[([^\]]+)\]", text)
    assert references
    assert not {(t, c) for t, c in references if c not in fields.get(t, set())}


def test_no_personal_paths():
    for path in ROOT.rglob("*"):
        if path.suffix in {".tmdl", ".json", ".pbir", ".pbip"} and ".pbi" not in path.parts:
            text = path.read_text("utf-8")
            assert "Users\\" not in text and "E:\\" not in text, path
