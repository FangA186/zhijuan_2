"""Offline checks for current-template and canonical-curriculum gates."""
import json
import copy
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

from services.blueprint.generator import BlueprintGenerator
from services.exam.blueprint_service import BlueprintService
from services.exam.job_service import AcceptError, GenerationJobService
from services.exam.planning_service import PlanningService
from services.exam.template_generation import generation_template
from services.exam.template_structure import safe_template_structure

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name):
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


class Dev08TemplateContextTests(unittest.TestCase):
    def setUp(self):
        self.spec = fixture("dev08-chinese-spec.json")
        self.template = fixture("dev08-template-snapshot.json")
        self.template["structure"] = safe_template_structure(self.template["structure"])
        self.plan = {"plan_id": "plan-a", "confirmed": False, "revision": 2, "spec_revision": 4,
            "plan_hash": "a" * 64, "template_snapshot": self.template, "slots": [{"slot_id": "slot-a"}]}

    def test_template_service_projection_is_frozen_and_answer_free(self):
        raw = fixture("dev08-template-snapshot.json")
        selected = {**raw["confirmed_template"], "source_kind": "upload", "curriculum": raw["curriculum"],
            "match": raw["template_match"],
            "structure": raw["structure"],
            "policy": {"original_questions_to_author": False, "answer_visibility": "teacher_only"},
            "corrections_version": 1}
        with patch("services.curriculum.search_context.validate_search_context",
                   return_value=raw["curriculum"]), \
             patch("services.curriculum.search_context.validate_search_purpose", side_effect=lambda value: value), \
             patch("services.template_search.service.TemplateService.get_for_generation", return_value=selected):
            context = generation_template(self.spec)
        self.assertEqual(context["confirmed_template"], self.spec["confirmed_template"])
        self.assertNotIn("劝学", json.dumps(context, ensure_ascii=False))
        self.assertNotIn("question_text", context)
        self.assertEqual(context["curriculum"]["grade_match"], "exact")
        self.assertEqual(context["structure"]["sections"][0]["material_groups"][0]["slots"][0]["kind"], "short_answer")
        plan = BlueprintGenerator.generate(self.spec, spec_revision=4, template_context=context)
        groups = [slot for slot in plan["slots"] if slot["kind"] == "material_group"]
        self.assertEqual(len(groups), 2)
        self.assertEqual(plan["template_snapshot"]["curriculum"]["stage_code"], "junior")

    def test_wrong_textbook_stage_cannot_reach_template_service(self):
        curriculum = dict(self.template["curriculum"], stage_code="senior")
        with patch("services.curriculum.search_context.validate_search_context", return_value=curriculum), \
             patch("services.curriculum.search_context.validate_search_purpose", side_effect=lambda value: value), \
             patch("services.template_search.service.TemplateService.get_for_generation") as use_template:
            with self.assertRaisesRegex(ValueError, "学段"):
                generation_template(self.spec)
            use_template.assert_not_called()

    def test_generation_projection_requires_the_current_confirmation_pointer(self):
        from services.template_search.generation import get_for_generation
        template_id = self.template["confirmed_template"]["template_id"]
        confirmation_id = self.template["confirmed_template"]["confirmation_id"]
        confirmation = {**self.template["confirmed_template"], "curriculum": self.template["curriculum"],
            "purpose": self.spec["purpose"], "corrections_version": 1,
            "source_completeness_acknowledged": False, "confirmed_at": "fixture"}
        selection = {**self.template["confirmed_template"], "curriculum": self.template["curriculum"],
                     "purpose": self.spec["purpose"]}
        snapshot = {"source_kind": "upload", "template_id": template_id, "template_version": 2, "structure_version": 2,
            "complete": True, "completeness_evidence": {"source_complete": True, "manual_check_required": False},
            "review_items": [], "structure": fixture("dev08-template-snapshot.json")["structure"],
            "source_region": None, "match": self.template["template_match"]}

        class Repository:
            def get_current_selection(self): return selection
            def get_confirmation(self, value): return confirmation if value == confirmation_id else None
            def get_template(self, value, version=None): return snapshot if value == template_id else None

        repository = Repository()
        args = (repository, self.spec["confirmed_template"])
        kwargs = {"region": self.spec["region"], "curriculum": self.template["curriculum"], "purpose": self.spec["purpose"]}
        with patch("services.template_search.generation.validate_search_context",
                   return_value=self.template["curriculum"]):
            result = get_for_generation(*args, **kwargs)
            self.assertEqual(result["confirmation_id"], confirmation_id)
            selection.update(confirmation_id="confirm-new", template_id="tpl-new")
            with self.assertRaisesRegex(ValueError, "当前参考模板确认已变化"):
                get_for_generation(*args, **kwargs)

    def test_old_plan_is_rejected_after_current_template_changes(self):
        selected = copy.deepcopy(self.plan["template_snapshot"])
        selected["confirmed_template"].update(template_id="tpl-new", confirmation_id="confirm-new")
        blueprint = {**self.plan, "confirmed": True}

        class Repository:
            find_calls = 0
            def find_by_plan(self, *args):
                self.find_calls += 1
                return None

        previous, repo = GenerationJobService._repository, Repository()
        GenerationJobService._repository = repo
        try:
            with patch.object(BlueprintService, "get_blueprint", return_value=blueprint), \
                 patch("services.exam.job_service.store.get_spec_revision", return_value=4), \
                 patch("services.exam.job_service.store.get_canonical_spec", return_value=self.spec), \
                 patch("services.exam.template_generation.generation_template", return_value=selected):
                with self.assertRaises(AcceptError) as error:
                    GenerationJobService.accept_job()
            self.assertEqual(error.exception.body["code"], "TEMPLATE_CONFIRMATION_STALE")
            self.assertEqual(repo.find_calls, 0)
            with patch("services.exam.blueprint_service.store.get_blueprint", return_value=blueprint), \
                 patch("services.exam.blueprint_service.store.get_canonical_spec", return_value=self.spec), \
                 patch("services.exam.blueprint_service.generation_template", return_value=selected), \
                 patch("services.exam.blueprint_service.store.confirm_blueprint") as confirm:
                with self.assertRaisesRegex(ValueError, "旧规划不能确认"):
                    BlueprintService.confirm_blueprint(self.plan["plan_id"])
                confirm.assert_not_called()
        finally:
            GenerationJobService._repository = previous
        planning_repo = Mock()
        planning_repo.get.return_value = {"job_id": "active-a", "status": "RUNNING",
            "spec_revision": 4, "skeleton": {"template_snapshot": self.plan["template_snapshot"]}}
        with patch("services.exam.planning_service.store.get_spec_revision", return_value=4), \
             patch("services.exam.planning_service.store.get_canonical_spec", return_value=self.spec), \
             patch("services.exam.planning_service.generation_template", return_value=selected), \
             patch("services.exam.planning_service.GenerationJobService.runtime_readiness") as readiness:
            with self.assertRaisesRegex(ValueError, "确认模板已变化"):
                PlanningService.start("new-request", 4, planning_repo)
            planning_repo.admit.assert_not_called()
            readiness.assert_not_called()


if __name__ == "__main__":
    unittest.main()
