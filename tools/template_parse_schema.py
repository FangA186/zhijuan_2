"""Compose parser output from the canonical TemplateDocument v2 contract."""
import copy
import json
from pathlib import Path


def template_parse_schema():
    contracts = Path(__file__).resolve().parents[1] / "contracts"
    if not (contracts / "template-parse-result-v2.schema.json").is_file():
        contracts = Path("/app/contracts")
    result = json.loads((contracts / "template-parse-result-v2.schema.json").read_text())
    document = json.loads((contracts / "template-document-v2.schema.json").read_text())
    definitions = {f"template_document_{name}": _prefix_refs(value)
                   for name, value in document["$defs"].items()}
    root = {key: value for key, value in document.items()
            if key not in {"$schema", "$id", "title", "$defs"}}
    result["properties"]["document"] = _prefix_refs(root)
    result["properties"]["answers"]["items"]["properties"]["blocks"]["items"] = {
        "$ref": "#/$defs/template_document_block"}
    result["properties"]["unclassified"]["items"]["properties"]["source_anchor"] = {
        "$ref": "#/$defs/template_document_anchor"}
    result["$defs"] = definitions
    return result


def _prefix_refs(value):
    if isinstance(value, list):
        return [_prefix_refs(item) for item in value]
    if not isinstance(value, dict):
        return value
    result = copy.deepcopy(value)
    reference = result.get("$ref")
    if isinstance(reference, str) and reference.startswith("#/$defs/"):
        result["$ref"] = "#/$defs/template_document_" + reference.rsplit("/", 1)[1]
    return {key: _prefix_refs(item) for key, item in result.items()}
