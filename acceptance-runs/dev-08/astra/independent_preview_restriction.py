"""API upload plus isolated confirmation checks; never changes current selection."""
import base64
import copy
import json
from pathlib import Path
import sys
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.template_search.confirmations import TemplateConfirmations

OUT = Path(__file__).resolve().parent
report_name = sys.argv[1]
assert not (OUT / report_name).exists(), "Preserve earlier evidence"
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
api = "http://127.0.0.1:8018/v1/exams"
region = {"province_code": "310000", "city_code": "310100", "data_version": "cn-mainland-2023-06-30-v1"}
context = {"target_region": region, "source_region": None,
           "curriculum": {"textbook_id": "5f325e4e-50ac-4bf0-948d-00e1adf9b69d",
                          "subject": "语文", "grade": "高一", "volume": "必修 上册"}, "purpose": "review"}
with opener.open(api + "/templates/current-selection") as response:
    before = json.load(response)
records = []
for filename, expected in [("astra-explicit-partial-preview.pdf", False),
                           ("astra-benign-preview-watermark.pdf", True)]:
    payload = {**context, "files": [{"filename": filename, "content_base64": base64.b64encode(
        (OUT / "fixtures-embedded" / filename).read_bytes()).decode()}]}
    request = urllib.request.Request(api + "/templates/upload", data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    with opener.open(request, timeout=30) as response:
        template = json.load(response)
        http_status = response.status
    written = []
    class Repository:
        def get_template(self, *args):
            return copy.deepcopy(template)
        def create_confirmation(self, value):
            written.append(value)
        def save_version(self, *args):
            raise AssertionError("No structure edit requested")
    try:
        TemplateConfirmations(Repository()).confirm(template["template_id"], {
            "template_version": 1, "structure_version": 1, "target_region": region,
            "source_completeness_acknowledged": True})
        allowed, error = True, None
    except ValueError as exc:
        allowed, error = False, str(exc)
    records.append({"filename": filename, "template_id": template["template_id"],
        "http_status": http_status, "complete": template["complete"], "review_items": template["review_items"],
        "confirmation_allowed_in_isolated_repository": allowed, "confirmation_error": error,
        "expected_usable": expected, "status": "PASS" if template["complete"] == expected and allowed == expected else "FAIL"})
with opener.open(api + "/templates/current-selection") as response:
    after = json.load(response)
result = {"executor": "GPT-6-Astra", "model_calls": False, "api_confirmation_attempted": False,
          "current_selection_unchanged": before == after, "checks": records}
(OUT / report_name).write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result, ensure_ascii=False))
raise SystemExit(int(any(item["status"] != "PASS" for item in records) or before != after))
