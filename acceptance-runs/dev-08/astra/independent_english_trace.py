"""Offline English UI -> sidecar -> canonical planner/author trace; no live state."""
import copy
import hashlib
import json
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.api.store import ExamStore
from services.blueprint.planner import planning_input
from services.exam.generation_context import author_input
from services.exam.spec_service import SpecService

OUT = Path(__file__).resolve().parent
spec = json.loads((ROOT / "tests/fixtures/dev08-chinese-spec.json").read_text())
spec.update(subject_code="en", subject_label="英语", title="Synthetic English scope trace")
spec.pop("chinese_config", None)
spec["taught_scope"]["topics"] = ["community recycling"]
for section in spec["sections"]:
    section["topics"] = ["community recycling"]
spec["english_config"] = {"passage_themes": ["社区与环境"],
    "theme_prompt": "The passage must discuss recycling within the selected vocabulary.",
    "active_vocab_images": [{"filename": "synthetic-vocab.png", "page_num": 1, "order": 1,
        "rel_path": "synthetic-vocab.png", "url": "/synthetic-vocab.png"}], "is_vocab_customized": True}
local = ExamStore()
slot = {"slot_id": "en-01", "kind": "short_answer", "score_x100": 100, "order": 1,
        "section_id": "sec_read", "target_topic": "community recycling", "knowledge_ids": ["community recycling"]}
with patch("services.exam.spec_service.store", local):
    ui_saved = SpecService.update_spec(spec)
    canonical = local.get_canonical_spec()
    planner = planning_input(canonical, {"difficulty_distribution": {}, "slots": [slot]})
    author = author_input(canonical, slot, "en-01")
    before_revision = local.get_spec_revision()
    changed = copy.deepcopy(spec)
    changed["english_config"]["theme_prompt"] = "Changed teacher passage requirement."
    SpecService.update_spec(changed)
    after_revision = local.get_spec_revision()
    no_topics = copy.deepcopy(spec)
    no_topics["taught_scope"]["topics"] = []
    for section in no_topics["sections"]:
        section["topics"] = []
    try:
        SpecService.update_spec(no_topics)
        empty_topics_error = None
    except ValueError as exc:
        empty_topics_error = str(exc)
record = {"executor": "GPT-6-Astra", "real_api_mutations": False, "model_calls": False,
    "ui_response_preserves_english_config": "english_config" in ui_saved,
    "canonical_contains_english_config": "english_config" in canonical,
    "planner_input_contains_english_config": "english_config" in planner["spec"],
    "author_input_contains_english_config": "english_config" in author["spec"],
    "sidecar_change_increments_spec_revision": after_revision > before_revision,
    "empty_topics_error": empty_topics_error,
    "vocabulary_image_or_theme_alternate_production_injection_found": False,
    "status": "FAIL",
    "source_files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in (
        "services/exam/spec_service.py", "services/exam/spec_validation.py", "services/api/store_state.py",
        "services/exam/planning_service.py", "services/blueprint/planner.py", "services/exam/generation_context.py")}}
(OUT / "english-constraint-trace-initial.json").write_text(json.dumps(record, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({key: value for key, value in record.items() if key != "source_files"}, ensure_ascii=False))
