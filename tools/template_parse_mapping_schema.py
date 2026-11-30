"""Load the compact semantic mapping contract used for template parsing."""
import json
from pathlib import Path


def template_parse_mapping_schema():
    contracts = Path(__file__).resolve().parents[1] / "contracts"
    if not (contracts / "template-parse-map-v1.schema.json").is_file():
        contracts = Path("/app/contracts")
    return json.loads((contracts / "template-parse-map-v1.schema.json").read_text(encoding="utf-8"))
