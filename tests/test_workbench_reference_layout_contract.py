import unittest

from fastapi import HTTPException

from services.workbench.layout_workflow import assert_lockable, binding_hash, bound_materials, bound_questions
from services.workbench.snapshot import _reference_layout_projection
from services.workbench.reference_layout_worker import _preview_pages
from services.workbench.reference_layout_renderer import render_reference_template


class ReferenceLayoutContractTests(unittest.TestCase):
    def test_unscaled_photo_candidate_cannot_be_locked(self):
        with self.assertRaises(HTTPException) as error:
            assert_lockable({"pages": [{"page": 1, "page_size_pt": None,
                "physical_page_status": "candidate_requires_confirmation", "elements": []}]}, [], [], [])
        self.assertEqual(error.exception.status_code, 422)
        self.assertIn("物理尺寸无法判断", error.exception.detail)

    def test_locked_geometry_requires_explicit_nonordinal_bindings(self):
        page = {"page": 1, "page_size_pt": {"width": 595, "height": 842},
            "physical_page_status": "pdf_mediabox", "elements": [{"role": "question",
                "type": "text",
                "question_ref": "src:a:p1:q1", "bbox": {"x": 10, "y": 20, "width": 500, "height": 40},
                "confidence": .95}]}
        binding = [{"question_ref": "src:a:p1:q1", "structure_question_id": "s9", "template_slot_id": "slot9"}]
        assert_lockable({"pages": [page]}, binding, [], [])
        with self.assertRaises(HTTPException):
            assert_lockable({"pages": [page]}, [dict(binding[0], template_slot_id="")], [], [])

    def test_public_projection_hides_extracted_text_and_storage_paths(self):
        projected = _reference_layout_projection({"template_id": "t", "source_sha256": "abc",
            "layout_hash": "def", "status": "REVIEW_REQUIRED", "layout": {"pages": [{
                "page": 1, "page_size_pt": None, "source_page": {"asset_id": "a",
                    "candidate_preview_asset_id": "crop", "storage_key": "secret/path"},
                "elements": [{"id": "e", "role": "fixed", "type": "text", "fixed_text": "old answer",
                    "bbox": None, "confidence": .2}]}]}, "fit_report": {"overflow": [{"page": 2,
            "region_id": "r", "question_id": "q", "delta_pt": 12}]}, "render_files": [{
                "asset_id": "x", "filename": "out.pdf", "storage_key": "secret/out.pdf"}]})
        dumped = str(projected)
        self.assertNotIn("old answer", dumped)
        self.assertNotIn("secret/", dumped)
        self.assertIn("crop", dumped)
        self.assertEqual(projected["fit_report"]["overflow"][0]["delta_pt"], 12)
        self.assertNotIn("storage_key", projected["render_files"][0])

    def test_binding_hash_is_stable_and_question_text_projection_uses_public_candidate(self):
        questions = [{"question_ref": "r1", "structure_question_id": "s1", "template_slot_id": "q1"}]
        self.assertEqual(binding_hash(questions, []), binding_hash(questions, []))
        rows = [{"slot_id": "q1", "candidate": {"public": {"prompt": [{"type": "text", "text": "new"}],
            "options": [{"content": [{"type": "text", "text": "choice"}]}]}}}]
        result = bound_questions(questions, rows)
        self.assertEqual(result[0]["id"], "r1")
        self.assertIn("new", [item["text"] for item in result[0]["content"]])
        self.assertIn("choice", [item["text"] for item in result[0]["content"]])

    def test_material_group_mapping_keeps_parent_content_separate(self):
        rows = [{"slot_id": "group-slot", "candidate": {"public": {
            "kind": "material_group", "material_group_id": "mg1",
            "prompt": [{"type": "text", "text": "shared passage"}]}}}]
        result = bound_materials([{"content_ref": "material_group:source1",
            "generation_material_group_id": "mg1"}], rows)
        self.assertEqual(result, {"material_group:source1": "shared passage"})

    def test_virtual_preview_uses_pixel_ratio_without_calibrating_source_pages(self):
        candidates = [{"page": n, "page_size_pt": None, "source_pixel_size": [500, 1000],
            "physical_page_status": "candidate_requires_confirmation",
            "source_page": {"asset_id": "photo", "bbox_px": [0, (n-1)*1000, 500, n*1000]},
            "elements": [{"id": f"e{n}", "bbox": None, "bbox_normalized": {
                "x": .1, "y": .2, "width": .4, "height": .1}}]} for n in (1, 2)]
        preview = _preview_pages(candidates, [{"asset_id": "photo", "width": 1000, "height": 2000}])
        self.assertEqual(len(preview), 1)
        self.assertEqual(preview[0]["page_size_pt"], {"width": 1000, "height": 2000})
        self.assertEqual(preview[0]["elements"][1]["bbox"], {"x": 50, "y": 1200, "width": 200, "height": 100})
        self.assertIsNone(candidates[0]["page_size_pt"])

    def test_renderer_builds_one_unscaled_photo_page_without_locking(self):
        page = _preview_pages([{ "page": 1, "physical_page_status": "candidate_requires_confirmation",
            "source_page": {"asset_id": "photo", "bbox_px": [0, 0, 500, 1000]},
            "elements": [{"id": "e1", "page": 1, "role": "unknown", "type": "text",
                "question_ref": "candidate:q1", "bbox_normalized": {"x": .1, "y": .2,
                    "width": .6, "height": .1}, "confidence": .5}]}],
            [{"asset_id": "photo", "width": 1000, "height": 2000}])[0]
        record = {"status": "REVIEW_REQUIRED", "version": 1, "layout_hash": "a" * 64,
            "source_sha256": "b" * 64, "layout": {"pages": [page]}}
        _, _, report = render_reference_template(record, {"questions": [], "fields": {}}, preview=True)
        self.assertEqual(report["status"], "PREVIEW")
        self.assertFalse(report["accepted"])
        self.assertFalse(report["physical_size_calibrated"])
        self.assertEqual(report["page_count"], 1)


if __name__ == "__main__":
    unittest.main()
