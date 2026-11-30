"""Real registered-page OCR plus isolated canonical constraint trace; no models."""
import copy
import hashlib
import json
import os
from pathlib import Path
import sys
import time
import urllib.request
from unittest.mock import patch

os.environ["ZHIJUAN_SKIP_DOTENV"] = "1"
os.environ["DATABASE_URL"] = ""
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from services.api.store import ExamStore
from services.blueprint.generator import BlueprintGenerator
from services.blueprint.planner import planning_input
from services.exam.generation_context import author_input
from services.exam.question_review import review_candidate
from services.exam.spec_service import SpecService
from services.validators import validate_candidate

OUT = Path(__file__).resolve().parent / sys.argv[1]
assert not OUT.exists()
book = "1dd3661a-77ff-49cc-acff-bc608fcdd9cf"
op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
with op.open(f"http://127.0.0.1:8018/v1/curriculum/materials/{book}/vocab") as response:
    record = json.load(response)
spec = json.loads((ROOT / "examples/exam-spec-primary.json").read_text())
spec.update(stage="senior", stage_year=1, grade_label="高一", subject_code="english", subject_label="英语",
    textbook="沪外教版", module="必修 第一册", material_id=book, total_score_x100=200)
spec["taught_scope"].update(topics=[], scope_confirmed=True)
spec["sections"] = [{"id": "en_choice", "title": "选择题", "question_type": "single_choice", "count": 1, "score_each_x100": 200, "topics": []}]
spec["english_config"] = {"active_vocab_images": [record["images"][0]], "is_vocab_customized": True,
    "passage_themes": ["社区与环境"], "theme_prompt": "Describe a school recycling activity within the selected vocabulary."}
spec["english_constraints"] = {"textbook_id": "client-forged", "constraints_hash": "0" * 64}
local = ExamStore()
started = time.monotonic()
with patch("services.exam.spec_service.store", local):
    saved = SpecService.update_spec(spec)
    canonical = local.get_canonical_spec()
    snapshot = canonical["english_constraints"]
    revision = local.get_spec_revision()
    plan = BlueprintGenerator.generate(canonical, spec_revision=revision)
    local.save_blueprint(plan)
    local.confirm_blueprint(plan["plan_id"], revision)
    planner = planning_input(canonical, plan)
    slot = plan["slots"][0]
    slot["question_revision_id"] = "independent-en-ocr-1"
    author = author_input(canonical, slot, "independent-en-1")
    class ReviewerCapture:
        def __init__(self):
            self.spec, self.slot = canonical, slot
        def run(self, role, payload, schema):
            self.payload = payload
            return {"question_revision_id": slot["question_revision_id"], "action": "manual_review", "issues": [], "summary": "Synthetic reviewer transport capture; no model execution."}
    reviewer = ReviewerCapture()
    review_candidate(reviewer, {}, {}, None)
    validation = validate_candidate(author["output_skeleton"], slot, canonical)
    scope_check = next(item for item in validation["rule_checks"] if item["check_code"] == "ENGLISH_VOCAB_SCOPE")
    changed = copy.deepcopy(saved)
    changed["english_config"]["theme_prompt"] = "Describe a different recycling activity selected by the teacher."
    SpecService.update_spec(changed, expected_revision=revision)
    new_canonical = local.get_canonical_spec()
    try:
        local.confirm_blueprint(plan["plan_id"], revision)
        stale_rejected = False
    except ValueError:
        stale_rejected = True
    forged = copy.deepcopy(saved)
    forged["english_config"]["active_vocab_images"][0]["url"] = "https://example.com/unregistered.jpg"
    try:
        SpecService.update_spec(forged)
        external_rejected = False
    except ValueError:
        external_rejected = True
checks = {"real_ocr_words_frozen": bool(snapshot["allowed_vocabulary"]) and len(snapshot["pages"]) == 1,
    "client_snapshot_rebuilt": snapshot["textbook_id"] == book and snapshot["constraints_hash"] != "0" * 64,
    "sidecar_separated_from_canonical": "english_config" in saved and "english_config" not in canonical,
    "empty_topics_accepted_with_trusted_snapshot": canonical["taught_scope"]["topics"] == [] and bool(plan["slots"]),
    "planner_allowed_scope_visible": planner["slots"][0]["allowed_knowledge_ids"] == ["英语词汇范围"],
    "author_receives_frozen_vocabulary_and_theme": author["spec"]["english_constraints"] == snapshot,
    "reviewer_receives_same_frozen_constraints": reviewer.payload["spec"]["english_constraints"] == snapshot,
    "vocabulary_quality_stays_review": scope_check["status"] == "REVIEW" and scope_check["manual_allowed"],
    "theme_change_invalidates_old_plan": local.get_spec_revision() > revision and stale_rejected and not local.get_blueprint()["confirmed"],
    "theme_change_changes_constraint_hash": new_canonical["english_constraints"]["constraints_hash"] != snapshot["constraints_hash"],
    "external_page_override_rejected": external_rejected}
files = ("services/exam/english_constraints.py", "services/exam/english_vocab_sources.py", "services/exam/spec_service.py", "services/exam/spec_validation.py", "services/blueprint/planner.py", "tools/vocab_ocr.py")
result = {"executor": "GPT-6-Astra", "status": "PASS" if all(checks.values()) else "FAIL",
    "model_calls": 0, "real_ocr": True, "mocked_ocr": False, "fake_model_reviewer_capture": True,
    "api_methods": ["GET"], "live_spec_or_selection_mutations": False, "elapsed_seconds": round(time.monotonic() - started, 2),
    "book_id": book, "page": snapshot["pages"][0], "vocabulary_count": len(snapshot["allowed_vocabulary"]),
    "constraints_hash": snapshot["constraints_hash"], "checks": checks,
    "source_files": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in files},
    "limitation": "Real local OCR and service transformations; in-memory store and reviewer capture. No live API save, browser English save, actual planner/author/reviewer output or English student artifact is claimed."}
OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({key: result[key] for key in ("status", "elapsed_seconds", "vocabulary_count", "checks")}, ensure_ascii=False))
