"""Synthetic answer-only source must never become a complete usable exam."""
import base64
import copy
import io
import json
from pathlib import Path
import sys
import urllib.request
import zipfile
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.template_search.confirmations import TemplateConfirmations

OUT = Path(__file__).resolve().parent / sys.argv[1]
assert not OUT.exists()
lines = ["上海市高一语文参考答案", "总分2分 考试时间30分钟", "一、选择题（共1小题，每题2分）",
         "1. A。该选项正确，因为相关说法符合材料中的主要观点，其余选项均为错误理解。"]
doc = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
doc += ''.join(f'<w:p><w:r><w:t>{escape(line)}</w:t></w:r></w:p>' for line in lines)
doc += '</w:body></w:document>'
stream = io.BytesIO()
with zipfile.ZipFile(stream, "w", zipfile.ZIP_DEFLATED) as archive:
    archive.writestr("word/document.xml", doc)
    archive.writestr("[Content_Types].xml", '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
region = {"province_code": "310000", "city_code": "310100", "data_version": "cn-mainland-2023-06-30-v1"}
payload = {"target_region": region, "source_region": None, "purpose": "review",
           "curriculum": {"textbook_id": "5f325e4e-50ac-4bf0-948d-00e1adf9b69d", "subject": "语文", "grade": "高一", "volume": "必修 上册"},
           "files": [{"filename": "astra-synthetic-answer-only.docx", "content_base64": base64.b64encode(stream.getvalue()).decode()}]}
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
api = "http://127.0.0.1:8018/v1/exams"
with opener.open(api + "/templates/current-selection") as response:
    before = json.load(response)
request = urllib.request.Request(api + "/templates/upload", data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"}, method="POST")
with opener.open(request, timeout=30) as response:
    template = json.load(response)
class Repository:
    def get_template(self, *args):
        return copy.deepcopy(template)
    def create_confirmation(self, value):
        pass
try:
    TemplateConfirmations(Repository()).confirm(template["template_id"], {"template_version": 1, "structure_version": 1,
        "target_region": region, "source_completeness_acknowledged": True})
    allowed, error = True, None
except ValueError as exc:
    allowed, error = False, str(exc)
with opener.open(api + "/templates/current-selection") as response:
    after = json.load(response)
record = {"executor": "GPT-6-Astra", "model_calls": 0, "synthetic_source": True,
    "source_header_only": lines[0], "template_id": template["template_id"],
    "complete": template["complete"], "review_items": template["review_items"],
    "confirmation_allowed_in_isolated_repository": allowed, "confirmation_error": error,
    "api_confirmation_attempted": False, "current_selection_unchanged": before == after,
    "status": "PASS" if not template["complete"] and not allowed and before == after else "FAIL"}
OUT.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
print(json.dumps(record, ensure_ascii=False))
