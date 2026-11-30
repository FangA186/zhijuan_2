"""Confirm a synthetic template and save a real-catalog Chinese spec; never runs a model."""
import copy
import json
from pathlib import Path
import urllib.request

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
DESTINATION = OUT / "prepared-generation-context.json"
if DESTINATION.exists():
    raise SystemExit("Preparation already recorded; inspect existing state before any repeat")
API = "http://127.0.0.1:8018/v1/exams"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
template = json.loads((OUT / "api-astra-material-groups.json").read_text())
region = template["target_region"]
sections = template["structure"]["sections"]
read_id, essay_id = (section["section_id"] for section in sections)
scores = [100, 200, 100, 200]
slots = [{"slot_id": f"{read_id}:slot:{index}", "order": index,
          "question_type": "short_answer" if index % 2 else "fill_blank", "score_x100": score,
          "material_group_id": f"mg_{read_id}_{1 if index <= 2 else 2}"}
         for index, score in enumerate(scores, 1)]
correction = {"structure": {"title": template["structure"]["title"], "duration_minutes": 30,
    "total_score_x100": 1600, "sections": [
        {"section_id": read_id, "title": sections[0]["title"], "count": 4,
         "item_scores_x100": scores, "slots": slots},
        {"section_id": essay_id, "title": sections[1]["title"], "count": 1,
         "item_scores_x100": [1000]}]}}
payload = {"template_version": 1, "structure_version": 1, "target_region": region,
           "corrections": correction, "source_completeness_acknowledged": True}
record = {"executor": "GPT-6-Astra", "real_model_calls": False, "confirmation_request": payload}


def call(method, path, value=None, etag=None):
    headers = {"Content-Type": "application/json"}
    if etag:
        headers["If-Match"] = etag
    request = urllib.request.Request(API + path, method=method, headers=headers,
        data=json.dumps(value, ensure_ascii=False).encode() if value is not None else None)
    with OPENER.open(request, timeout=30) as response:
        return response.status, response.headers.get("ETag"), json.load(response)


status, _, confirmation = call("POST", f"/templates/{template['template_id']}/confirm", payload)
assert status == 200
record["confirmation"] = confirmation
DESTINATION.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
status, _, selection = call("GET", "/templates/current-selection")
assert status == 200 and selection["confirmation_id"] == confirmation["confirmation_id"]
spec = json.loads((ROOT / "tests/fixtures/dev08-chinese-spec.json").read_text())
spec.update(title="DEV-08 Astra 高一语文独立验收卷", region=region, stage="senior", stage_year=1,
            grade_label="高一", textbook="统编版高一必修 上册", module="必修 上册",
            material_id=template["curriculum"]["textbook_id"], duration_minutes=30)
spec["confirmed_template"] = {key: copy.deepcopy(confirmation[key]) for key in
    ("template_id", "template_version", "structure_version", "confirmation_id", "target_region")}
spec["sections"] = [{"id": patch["section_id"], "title": patch["title"],
    "question_type": "material_group" if index == 0 else "essay", "count": patch["count"],
    "score_each_x100": patch["item_scores_x100"][0], "item_scores_x100": patch["item_scores_x100"],
    "total_score_x100": sum(patch["item_scores_x100"]), "topics": []}
    for index, patch in enumerate(correction["structure"]["sections"])]
spec["chinese_config"] = {"poetry_list": ["《赤壁赋》苏轼"], "theme_prompt": "理解景物描写与情感变化",
    "writing_prompt": "写一篇记叙文，讲述一次在困难中获得成长的经历；围绕责任与坚持，约600字，不得改为议论文。"}
_, etag, previous = call("GET", "/current/spec")
status, new_etag, saved = call("PUT", "/current/spec", spec, etag)
assert status == 200 and saved["confirmed_template"] == spec["confirmed_template"]
record.update(spec_request=spec, spec_saved=saved, old_etag=etag, new_etag=new_etag,
              original_spec_title=previous.get("title"), status="PREPARED_NOT_GENERATED")
DESTINATION.write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
print({"status": record["status"], "template_id": confirmation["template_id"],
       "template_version": confirmation["template_version"], "etag": new_etag,
       "sections": len(saved["sections"]), "total_score_x100": saved["total_score_x100"]})
