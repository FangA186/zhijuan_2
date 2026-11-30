"""Explicit isolated confirmation to prepare browser states; never calls a model."""
import json
from pathlib import Path
import sys
import urllib.request

OUT = Path(__file__).resolve().parent
mode = sys.argv[1]
assert mode in {"negative", "material", "images", "material_after_images"}
path = OUT / f"{mode}-selection-astra-r3.json"
if path.exists():
    raise SystemExit("Selection already recorded; do not repeat implicitly")
source = {"negative": "preview-failure-unmatched-setup.json", "images": "multi-image-api-r3.json"}.get(
    mode, "api-astra-material-groups.json")
record = json.loads((OUT / source).read_text())
template_id = record["template"]["template_id"] if "template" in record else record["template_id"]
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
base = f"http://127.0.0.1:8018/v1/exams/templates/{template_id}"
with opener.open(base, timeout=30) as response:
    template = json.load(response)
payload = {"template_version": template["template_version"], "structure_version": template["structure_version"],
           "target_region": template["target_region"], "source_completeness_acknowledged": True}
request = urllib.request.Request(base + "/confirm", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
with opener.open(request, timeout=30) as response:
    confirmation = json.load(response)
    status = response.status
path.write_text(json.dumps({"executor": "GPT-6-Astra", "mode": mode, "http_status": status,
    "purpose": "API test preparation only; original content is a new synthetic fixture",
    "confirmation": confirmation}, ensure_ascii=False, indent=2) + "\n")
print({"http_status": status, "template_id": template_id,
       "confirmation_id": confirmation["confirmation_id"], "template_version": confirmation["template_version"]})
