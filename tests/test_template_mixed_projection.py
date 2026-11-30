"""Pure synthetic end-to-end checks for mixed confirmed-template projections."""
import json
import unittest
import copy

from services.blueprint.template_slots import build_template_slots
from services.exam.template_constraints import validate_generation_slot
from services.exam.template_structure import safe_template_structure
from services.template_documents.contracts import public_structure
from services.template_search.generation import _validate_safe_structure


def question(question_id, kind, score, materials=(), children=()):
    return {"id": question_id, "number_label": question_id, "kind": kind, "score_x100": score,
            "blocks": [], "material_ids": list(materials), "children": list(children), "options": []}


def document():
    grouped_a = question("group-a", "material_group", 500, ["PRIVATE_MATERIAL_A", "PRIVATE_MATERIAL_B"], [
        question("q3", "solution", 300), question("q4", "fill_blank", 200, ["PRIVATE_MATERIAL_A"]),
    ])
    grouped_b = question("group-b", "material_group", 200, ["PRIVATE_MATERIAL_D"], [
        question("q8", "short_answer", 200),
    ])
    return {
        "document": {"id": "doc", "title": "合成卷", "duration_minutes": 60,
                     "total_score_x100": 1300,
                     "blocks": [{"id": "private-doc", "type": "text", "origin": "teacher",
                                 "text": "PRIVATE_BODY_TEXT", "source_anchor": None, "source_ids": []}],
                     "source_ids": []},
        "sections": [
            {"id": "sec_regular", "title": "普通题型混合", "score_x100": 300, "blocks": [], "materials": [],
             "questions": [question("q1", "single_choice", 100), question("q2", "fill_blank", 200)]},
            {"id": "sec_mixed", "title": "材料与普通题混排", "score_x100": 1000,
             "blocks": [{"id": "private-section-block", "type": "text", "text": "PRIVATE_BODY_TEXT"}],
             "materials": [{"id": f"PRIVATE_MATERIAL_{letter}", "blocks": [{"id": f"private-{letter}", "type": "image",
                          "origin": "teacher", "text": f"PRIVATE_MATERIAL_TEXT_{letter}", "asset_id": f"PRIVATE_ASSET_{letter}",
                          "source_anchor": None, "source_ids": []}]}
                          for letter in "ABCD"],
             "questions": [grouped_a, question("q5", "single_choice", 100),
                           question("q6", "fill_blank", 100, ["PRIVATE_MATERIAL_C"]),
                           question("q7", "true_false", 100), grouped_b]},
        ], "assets": [{"id": f"PRIVATE_ASSET_{letter}", "filename": "private.png", "media_type": "image/png",
                        "role": "embedded_image"} for letter in "ABCD"],
    }


def spec():
    return {"subject_code": "math", "subject_label": "数学", "taught_scope": {"topics": ["代数"], "excluded_topics": []},
        "total_score_x100": 1300, "sections": [
            {"id": "sec_regular", "question_type": "single_choice", "count": 2,
             "item_scores_x100": [100, 200], "total_score_x100": 300, "topics": ["代数"]},
            {"id": "sec_mixed", "question_type": "material_group", "count": 6,
             "item_scores_x100": [300, 200, 100, 100, 100, 200], "total_score_x100": 1000, "topics": ["代数"]},
        ]}


class MixedTemplateProjectionTests(unittest.TestCase):
    def test_mixed_projection_survives_every_safe_generation_boundary_in_order(self):
        projected = public_structure(document())
        _validate_safe_structure(projected)
        safe = safe_template_structure(projected)
        generated = build_template_slots(spec(), safe)
        context = {"structure": safe, "template_policy": {"curriculum_match": {}}, "template_match": {}}
        for slot in generated:
            slot["template_curriculum_match"] = {"source_match": {}}
            validate_generation_slot(context, slot)
        leaves = [child for slot in generated for child in (slot.get("child_slots") or [slot])]
        self.assertEqual([(item["template_slot_id"], item["kind"], item["score_x100"]) for item in leaves], [
            ("q1", "single_choice", 100), ("q2", "fill_blank", 200),
            ("q3", "solution", 300), ("q4", "fill_blank", 200), ("q5", "single_choice", 100),
            ("q6", "fill_blank", 100), ("q7", "true_false", 100), ("q8", "short_answer", 200),
        ])
        mixed = safe["sections"][1]
        self.assertEqual(mixed["question_type"], "material_group")
        self.assertEqual([slot.get("material_group_id") for slot in mixed["slots"]], [
            mixed["material_groups"][0]["material_group_id"], mixed["material_groups"][0]["material_group_id"],
            None, mixed["material_groups"][1]["material_group_id"], None,
            mixed["material_groups"][2]["material_group_id"],
        ])
        self.assertEqual(sum(slot["score_x100"] for slot in leaves), 1300)
        public = json.dumps({"structure": safe, "slots": generated})
        for private in ("PRIVATE_MATERIAL_A", "PRIVATE_MATERIAL_B", "PRIVATE_MATERIAL_C", "PRIVATE_MATERIAL_D"):
            self.assertNotIn(private, public)
        for private in ("PRIVATE_BODY_TEXT", "PRIVATE_MATERIAL_TEXT_A", "PRIVATE_ASSET_A"):
            self.assertNotIn(private, public)

    def test_mixed_projection_still_rejects_slot_or_group_mismatch(self):
        projected = public_structure(document())
        _validate_safe_structure(projected)
        safe = safe_template_structure(projected)
        generated = build_template_slots(spec(), safe)
        context = {"structure": safe, "template_policy": {"curriculum_match": {}}, "template_match": {}}
        for slot in generated:
            slot["template_curriculum_match"] = {"source_match": {}}
        standalone = next(slot for slot in generated if slot["kind"] == "true_false")
        wrong_type = copy.deepcopy(standalone)
        wrong_type["kind"] = "essay"
        with self.assertRaisesRegex(ValueError, "冻结模板的小题结构"):
            validate_generation_slot(context, wrong_type)
        grouped = next(slot for slot in generated if slot["kind"] == "material_group")
        wrong_child = copy.deepcopy(grouped)
        wrong_child["child_slots"][0]["score_x100"] += 1
        with self.assertRaisesRegex(ValueError, "冻结模板的小题结构"):
            validate_generation_slot(context, wrong_child)

    def test_mixed_essay_leaf_keeps_its_teacher_writing_binding(self):
        source = document()
        source["sections"][1]["title"] = "古诗文与写作综合"
        source["sections"][1]["questions"][1]["kind"] = "essay"
        projected = public_structure(source)
        safe = safe_template_structure(projected)
        chinese_spec = spec() | {"subject_code": "zh", "subject_label": "语文",
            "chinese_config": {"poetry_list": ["静夜思"], "writing_prompt": "写一篇成长故事",
                               "theme_prompt": "回忆一次经历"}}
        generated = build_template_slots(chinese_spec, safe)
        essay = next(slot for slot in generated if slot["kind"] == "essay")
        self.assertEqual(essay["target_topic"], "教师作文要求")
        self.assertEqual(essay["chinese_binding"]["kind"], "essay")
        self.assertEqual(essay["chinese_binding"]["writing_prompt"], "写一篇成长故事")
        optional = build_template_slots(chinese_spec | {"chinese_config": {"poetry_list": []}}, safe)
        optional_essay = next(slot for slot in optional if slot["kind"] == "essay")
        self.assertIsNone(optional_essay["chinese_binding"])
        self.assertTrue(optional_essay["knowledge_ids"])
        self.assertTrue(all((slot.get("chinese_binding") or {}).get("kind") != "poetry" for slot in optional))



if __name__ == "__main__":
    unittest.main()
