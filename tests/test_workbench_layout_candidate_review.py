import unittest

from services.workbench.layout_candidate_review import apply_candidate_review, versioned_candidate
from services.workbench.layout_workflow import assert_lockable
from fastapi import HTTPException


class LayoutCandidateReviewTests(unittest.TestCase):
    def test_merge_crops_and_preserve_page_facts_without_laundering_confidence(self):
        source_sha = "a" * 64
        record = {"version": 1, "layout_hash": "b" * 64, "source_sha256": source_sha,
            "question_bindings": [{"question_ref": "q1"}], "layout": {"pages": [
                {"page": 1, "source_pixel_size": [500, 1000], "physical_page_status": "candidate_requires_confirmation",
                    "source_page": {"asset_id": "photo", "bbox_px": [0, 0, 500, 1000]}, "elements": [
                        {"id": "e1", "role": "unknown", "type": "text", "confidence": .4,
                         "bbox_normalized": {"x": .1, "y": .2, "width": .4, "height": .1}}]},
                {"page": 2, "source_pixel_size": [500, 1000], "physical_page_status": "candidate_requires_confirmation",
                    "source_page": {"asset_id": "photo", "bbox_px": [500, 0, 1000, 1000]}, "elements": [
                        {"id": "e2", "role": "unknown", "type": "text", "confidence": .5,
                         "bbox_normalized": {"x": .1, "y": .2, "width": .4, "height": .1}}]}]}}
        elements = lambda element_id, ref: [{"id": element_id, "role": "question", "question_ref": ref,
            "bbox_normalized": {"x": .1, "y": .2, "width": .4, "height": .1},
            "handwriting_status": "not_applicable"}]
        configs = [{"page": 1, "page_order": 1, "physical_page_group": "one",
            "paper": "A3_LANDSCAPE", "columns": 2, "paper_evidence": "identified_standard", "elements": elements("e1", "q1")},
            {"page": 2, "page_order": 1, "physical_page_group": "one",
             "paper": "A3_LANDSCAPE", "columns": 2, "paper_evidence": "identified_standard", "elements": elements("e2", "q2")}]
        result = apply_candidate_review(record, configs, source_sha)
        locked = versioned_candidate(record, result)
        self.assertEqual(len(locked["layout"]["pages"]), 1)
        page = locked["layout"]["pages"][0]
        self.assertEqual(page["physical_page_status"], "teacher_measured")
        self.assertEqual([e["confidence"] for e in page["elements"]], [.4, .5])
        self.assertEqual([e["reviewed"]["layout_version"] for e in page["elements"]], [2, 2])
        self.assertEqual(page["elements"][1]["bbox_normalized"]["x"], .55)
        self.assertIsNone(locked["preview_asset_id"])
        self.assertEqual(locked["question_bindings"], [])

    def test_unknown_or_missing_box_still_blocks_lock(self):
        record = {"version": 1, "layout_hash": "b" * 64, "source_sha256": "a" * 64,
            "layout": {"pages": [{"page": 1, "page_size_pt": {"width": 400, "height": 600},
                "physical_page_status": "teacher_measured", "physical_measurement_evidence": "identified_standard",
                "elements": [{"id": "e",
                    "role": "unknown", "type": "text", "confidence": .99,
                    "reviewed": {"source_sha256": "a" * 64, "layout_version": 1, "disposition": "include"}}]}]}}
        with self.assertRaises(HTTPException): assert_lockable(record["layout"], [], [], [], source_sha256="a" * 64, version=1)

    def test_applied_source_order_changes_layout_only_not_source_manifest(self):
        sources = [{"asset_id": "photo1", "sha256": "1" * 64}, {"asset_id": "photo2", "sha256": "2" * 64}]
        record = {"version": 1, "layout_hash": "b" * 64, "source_sha256": "a" * 64,
            "source_files": sources, "layout": {"pages": [
                {"page": 1, "source_pixel_size": [500, 1000], "physical_page_status": "photo_candidate_requires_confirmation",
                    "source_page": {"asset_id": "photo1", "bbox_px": {"x": 0, "y": 0, "width": 500, "height": 1000}}, "elements": []},
                {"page": 2, "source_pixel_size": [500, 1000], "physical_page_status": "photo_candidate_requires_confirmation",
                    "source_page": {"asset_id": "photo2", "bbox_px": {"x": 0, "y": 0, "width": 500, "height": 1000}}, "elements": []}]}}
        configs = [{"page": 1, "page_order": 2, "physical_page_group": "p1", "paper": "ORIGINAL_RATIO", "columns": 1, "elements": []},
            {"page": 2, "page_order": 1, "physical_page_group": "p2", "paper": "ORIGINAL_RATIO", "columns": 1, "elements": []}]
        candidate = versioned_candidate(record, apply_candidate_review(record, configs, "a" * 64))
        self.assertEqual([page["source_page"]["asset_id"] for page in candidate["layout"]["pages"]], ["photo2", "photo1"])
        self.assertEqual(candidate["source_files"], sources)
        self.assertEqual(candidate["source_sha256"], "a" * 64)


if __name__ == "__main__":
    unittest.main()
