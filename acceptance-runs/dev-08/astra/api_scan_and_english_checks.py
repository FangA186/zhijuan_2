"""Actual isolated API uploads; preserve the teacher's current selection."""
import base64
import hashlib
import json
from pathlib import Path
import time
import urllib.request

OUT = Path(__file__).resolve().parent
target = OUT / "api-scan-and-english-astra-r2.json"
assert not target.exists()
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
base = "http://127.0.0.1:8018"
region = {"province_code": "310000", "city_code": "310100", "data_version": "cn-mainland-2023-06-30-v1"}
def get(path):
    with opener.open(base + path, timeout=30) as response:
        return json.load(response)
before = get("/v1/exams/templates/current-selection")
records = []
for filename, expected, english in (
    ("astra-image-only-two-page.pdf", True, False),
    ("astra-image-only-missing-page.pdf", False, False),
    ("astra-english-choice.docx", True, True),
):
    data = (OUT / "fixtures-embedded" / filename).read_bytes()
    curriculum = {"textbook_id": "1dd3661a-77ff-49cc-acff-bc608fcdd9cf" if english else "5f325e4e-50ac-4bf0-948d-00e1adf9b69d",
                  "subject": "英语" if english else "语文", "grade": "高一", "volume": "必修 第一册" if english else "必修 上册"}
    body = {"target_region": region, "source_region": None, "curriculum": curriculum, "purpose": "review",
            "files": [{"filename": filename, "content_base64": base64.b64encode(data).decode()}]}
    request = urllib.request.Request(base + "/v1/exams/templates/upload", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
    started = time.monotonic()
    with opener.open(request, timeout=100) as response:
        template = json.load(response)
        status = response.status
    evidence = template["completeness_evidence"]
    ref = template["file_refs"][0]
    record = {"filename": filename, "template_id": template["template_id"], "http_status": status,
        "complete": template["complete"], "expected_complete": expected,
        "section_count": len(template["structure"]["sections"]), "source_region": template["source_region"],
        "review_codes": [item["code"] for item in template["review_items"]],
        "completeness_evidence": evidence, "elapsed_seconds": round(time.monotonic() - started, 2),
        "asset_sha256_matches": ref["sha256"] == hashlib.sha256(data).hexdigest()}
    passed = status == 201 and template["complete"] == expected and record["asset_sha256_matches"]
    if filename == "astra-image-only-two-page.pdf":
        passed = passed and evidence["ocr_pages"] == [1, 2] and evidence["page_count"] == 2 and not evidence["missing_pages"]
        record["preview_http_statuses"] = []
        for page in (1, 2):
            path = f"/v1/exams/templates/{template['template_id']}/assets/{ref['asset_id']}/pages/{page}"
            with opener.open(base + path, timeout=30) as response:
                image = response.read()
                record["preview_http_statuses"].append(response.status)
                passed = passed and response.status == 200 and response.headers.get_content_type() == "image/png"
                (OUT / f"scan-pdf-preview-page-{page}.png").write_bytes(image)
    if filename == "astra-image-only-missing-page.pdf":
        passed = passed and 2 in evidence["missing_pages"] and not evidence["source_complete"]
    record["status"] = "PASS" if passed else "FAIL"
    records.append(record)
after = get("/v1/exams/templates/current-selection")
result = {"executor": "GPT-6-Astra", "model_calls": 0, "real_ocr": True,
    "api_confirmation_attempted": False, "current_selection_unchanged": before == after,
    "status": "PASS" if before == after and all(row["status"] == "PASS" for row in records) else "FAIL",
    "checks": records}
target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(result, ensure_ascii=False))
