"""Independent source-completeness checks, with no database or model calls."""
import copy
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.template_search.confirmations import TemplateConfirmations
from services.template_search.storage import validate_files
from services.template_search.structure import parse_structure

OUT = Path(__file__).resolve().parent
records = []
for name, expected in [("astra-summary-only.pdf", False), ("astra-missing-page.pdf", False),
                       ("astra-complete.pdf", True), ("astra-material-groups.pdf", True)]:
    path = OUT / "fixtures" / name
    parsed = parse_structure(validate_files([(name, path.read_bytes())]))
    records.append({"fixture": name, "status": "PASS" if parsed["complete"] == expected else "FAIL",
                    "complete": parsed["complete"], "review_items": parsed["review_items"],
                    "completeness_evidence": parsed["completeness_evidence"]})
    if name != "astra-summary-only.pdf":
        continue
    region = {"province_code": "110000", "city_code": "110100", "data_version": "cn-mainland-2023-06-30-v1"}
    snapshot = {**parsed, "template_id": "astra-summary-only", "template_version": 1,
                "structure_version": 1, "target_region": region, "source_region": None, "source_kind": "upload"}
    class Repository:
        def get_template(self, *args):
            return copy.deepcopy(snapshot)
        def save_version(self, *args):
            raise AssertionError("Incomplete source reached a write")
        def create_confirmation(self, *args):
            raise AssertionError("Incomplete source reached a confirmation")
    correction = copy.deepcopy(parsed["structure"])
    payload = {"template_version": 1, "structure_version": 1, "target_region": region,
               "source_completeness_acknowledged": True, "corrections": {"structure": correction}}
    try:
        TemplateConfirmations(Repository()).confirm("astra-summary-only", payload)
        status, actual = "FAIL", "accepted incomplete summary"
    except ValueError as exc:
        status, actual = "PASS", str(exc)
    records.append({"id": "ASTRA-PARSE-01-confirm", "status": status, "actual": actual})

files = ["services/template_search/structure.py", "services/template_search/confirmations.py",
         "services/template_search/question_body.py"]
result = {"executor": "GPT-6-Astra independent acceptance, second round", "real_model_calls": False,
          "source_files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                           for name in files if (ROOT / name).exists()}, "checks": records}
(OUT / "parsing-astra-r2.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(records, ensure_ascii=False, indent=2))
raise SystemExit(int(any(record["status"] != "PASS" for record in records)))
