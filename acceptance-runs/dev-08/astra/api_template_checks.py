"""Actual isolated API uploads, preview bytes and failure gates; no model calls."""
import base64
import hashlib
import io
import json
from pathlib import Path
import sys
import urllib.error
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
API = "http://127.0.0.1:8018/v1/exams"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
CONTEXT = {"target_region": {"province_code": "310000", "city_code": "310100",
             "data_version": "cn-mainland-2023-06-30-v1"}, "source_region": None,
           "curriculum": {"textbook_id": "5f325e4e-50ac-4bf0-948d-00e1adf9b69d",
             "subject": "语文", "grade": "高一", "volume": "必修 上册"}, "purpose": "review"}
records = []


def call(method, path, value=None):
    request = urllib.request.Request(API + path, method=method,
        data=json.dumps(value, ensure_ascii=False).encode() if value is not None else None,
        headers={"Content-Type": "application/json"})
    try:
        response = OPENER.open(request, timeout=40)
    except urllib.error.HTTPError as exc:
        response = exc
    with response:
        data = response.read()
        value = json.loads(data) if "application/json" in response.headers.get("Content-Type", "") else data
        return response.status, dict(response.headers), value


def check(name, ok, **details):
    records.append({"check": name, "status": "PASS" if ok else "FAIL", **details})


def upload(name, data, context=CONTEXT):
    status, _, record = call("POST", "/templates/upload", {**context,
        "files": [{"filename": name, "content_base64": base64.b64encode(data).decode()}]})
    check("upload:" + name, status == 201, http_status=status)
    return record


_, _, original_selection = call("GET", "/templates/current-selection")
_, _, regions = call("GET", "/regions")
check("regions", len(regions["provinces"]) == 31 and all(p["cities"] for p in regions["provinces"]),
      province_count=len(regions["provinces"]), city_count=sum(len(p["cities"]) for p in regions["provinces"]))
for name, expected in [("astra-summary-only.pdf", False), ("astra-missing-page.pdf", False),
                       ("astra-complete.pdf", True), ("astra-material-groups.pdf", True)]:
    data = (OUT / "fixtures-embedded" / name).read_bytes()
    template = upload(name, data)
    (OUT / ("api-" + name[:-4] + ".json")).write_text(json.dumps(template, ensure_ascii=False, indent=2) + "\n")
    check("complete:" + name, template["complete"] == expected, actual=template["complete"],
          template_id=template["template_id"], blocking=[x["code"] for x in template["review_items"] if x["blocking"]])
    ref = template["file_refs"][0]
    path = f"/templates/{template['template_id']}/assets/{ref['asset_id']}"
    status, headers, original = call("GET", path + "?download=1")
    check("original:" + name, status == 200 and hashlib.sha256(original).digest() == hashlib.sha256(data).digest(),
          http_status=status, disposition=headers.get("content-disposition"))
    status, headers, png = call("GET", path + "/pages/1")
    check("png-preview:" + name, status == 200 and headers.get("content-type") == "image/png"
          and png.startswith(b"\x89PNG\r\n\x1a\n"), http_status=status)
    if isinstance(png, bytes):
        (OUT / ("api-" + name[:-4] + "-page-1.png")).write_bytes(png)
    status, _, _ = call("GET", path + "/pages/2")
    check("page-bounds:" + name, status == 422, http_status=status)
    if name != "astra-complete.pdf":
        status, _, _ = call("POST", f"/templates/{template['template_id']}/confirm",
            {"template_version": 1, "structure_version": 1, "target_region": CONTEXT["target_region"],
             "source_completeness_acknowledged": True})
        check("unconfirmed-gate:" + name, status == 422, http_status=status)
    else:
        status, _, _ = call("POST", f"/templates/{template['template_id']}/confirm",
            {"template_version": 999, "structure_version": 1, "target_region": CONTEXT["target_region"]})
        check("stale-version", status == 409, http_status=status)

bad_context = {**CONTEXT, "target_region": {**CONTEXT["target_region"], "city_code": "330100"}}
status, _, _ = call("POST", "/templates/upload", {**bad_context, "files": [{"filename": "invalid-region.pdf",
    "content_base64": base64.b64encode(data).decode()}]})
check("invalid-province-city", status == 422, http_status=status)
docx = io.BytesIO()
paragraphs = ["Astra合成Word参考卷", "满分10分", "一、选择题（共2小题，每题5分）",
              "1. 合成材料中的景物是什么？", "2. 合成作者描写了什么季节？"]
with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as archive:
    archive.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
                     + "".join(f"<w:p><w:r><w:t>{line}</w:t></w:r></w:p>" for line in paragraphs) + "</w:body></w:document>")
template = upload("astra-word.docx", docx.getvalue())
ref = template["file_refs"][0]
status, headers, body = call("GET", f"/templates/{template['template_id']}/assets/{ref['asset_id']}?download=0")
check("docx-download", status == 200 and headers.get("content-disposition", "").startswith("attachment")
      and body == docx.getvalue(), http_status=status)
_, _, final_selection = call("GET", "/templates/current-selection")
check("upload-does-not-confirm", final_selection == original_selection)
result = {"executor": "GPT-6-Astra independent actual API acceptance", "endpoint": API,
          "real_model_calls": False, "checks": records}
(OUT / "api-template-checks-r2.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(records, ensure_ascii=False, indent=2))
raise SystemExit(int(any(item["status"] != "PASS" for item in records)))
