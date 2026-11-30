"""Teacher source reclassification moves trusted source content atomically."""
import unittest

from services.template_documents.draft_private import migrate_unclassified
from services.template_documents.source_anchors import validate_source_anchors
from services.template_documents.source_content import validate_source_text
from services.template_documents.validation import validate_coverage
from tests.test_template_documents import document


class PrivateMigrationTests(unittest.TestCase):
    def setUp(self):
        self.doc = document()
        self.doc["source_handling"].append({"source_id": "s2", "disposition": "unclassified",
            "teacher_acknowledged": False, "node_id": None, "reason": None})
        self.doc["unresolved"] = [{"id": "issue-s2", "kind": "unclassified_source",
            "node_id": None, "field": None, "reason": "待核对", "source_ids": ["s2"]}]
        self.segment = {"source_id": "s2", "asset_id": "asset-1", "page": 1,
            "paragraph_id": "p2", "bbox": None, "kind": "text", "text": "教师原文答案"}
        self.segments = [{"source_id": "s1", "asset_id": "asset-1", "page": 1,
            "paragraph_id": "p1", "bbox": None, "kind": "text", "text": "题干"}, self.segment]
        self.private = {"answers": [], "unclassified": [{"source_id": "s2",
            "text": "教师原文答案", "source_anchor": {"asset_id": "asset-1", "page": 1,
                "paragraph_id": "p2", "bbox": None}}]}

    def _validate(self, private):
        validate_coverage(self.doc, private, {"s1", "s2"})
        validate_source_anchors(self.doc, private, self.segments, {"asset-1"})
        validate_source_text(self.doc, private, self.segments)

    def test_classifying_as_document_removes_private_copy_and_keeps_exact_public_text(self):
        self.doc["source_handling"][1].update(disposition="document", node_id="q1")
        self.doc["unresolved"] = []
        self.doc["sections"][0]["questions"][0]["blocks"].append({
            "id": "teacher-source-s2", "type": "text", "origin": "source",
            "text": "教师原文答案", "rows": None, "asset_id": None, "source_ids": ["s2"],
            "source_anchor": {"asset_id": "asset-1", "page": 1, "paragraph_id": "p2", "bbox": None}})
        private = migrate_unclassified(self.doc, self.private, self.segments)
        self.assertEqual(private["unclassified"], [])
        self.assertFalse(private["answers"])
        self._validate(private)

    def test_classifying_as_answer_moves_exact_text_into_private_answers(self):
        self.doc["source_handling"][1].update(disposition="answer", node_id="q1")
        self.doc["unresolved"] = []
        private = migrate_unclassified(self.doc, self.private, self.segments)
        self.assertEqual(private["unclassified"], [])
        self.assertEqual(private["answers"][0]["blocks"][0]["text"], "教师原文答案")
        self.assertNotIn("教师原文答案", str(self.doc))
        self._validate(private)

    def test_undo_restores_trusted_unclassified_text_after_prior_answer_move(self):
        self.doc["source_handling"][1].update(disposition="unclassified", node_id=None)
        prior = {"answers": [{"question_id": "reference:s2", "source_ids": ["s2"],
            "blocks": [{"id": "b-s2", "type": "text", "origin": "source",
                "text": "教师原文答案", "rows": None, "asset_id": None, "source_ids": ["s2"],
                "source_anchor": {"asset_id": "asset-1", "page": 1, "paragraph_id": "p2", "bbox": None}}]}],
            "unclassified": []}
        private = migrate_unclassified(self.doc, prior, self.segments)
        self.assertEqual(private["answers"], [])
        self.assertEqual(private["unclassified"][0]["text"], "教师原文答案")
        self._validate(private)

    def test_teacher_answer_without_question_id_uses_private_reference_bucket(self):
        self.doc["source_handling"][1].update(disposition="answer", node_id=None)
        private = migrate_unclassified(self.doc, self.private, self.segments)
        self.assertEqual(private["answers"][0]["question_id"], "reference:s2")
        self.assertEqual(private["unclassified"], [])
        self._validate(private)

    def test_unclassified_image_requires_trusted_asset_reference(self):
        source = {"source_id": "img1", "asset_id": "asset-1", "page": 1,
            "paragraph_id": "img1", "bbox": None, "kind": "image", "asset_ref": "preview-1"}
        doc = document()
        doc["sections"][0]["questions"][0]["blocks"] = []
        doc["source_handling"] = [{"source_id": "img1", "disposition": "unclassified",
            "teacher_acknowledged": False, "node_id": None, "reason": None}]
        doc["unresolved"] = [{"id": "review-img1", "kind": "unclassified_source",
            "node_id": None, "field": None, "reason": "待核对", "source_ids": ["img1"]}]
        private = {"answers": [], "unclassified": [{"source_id": "img1", "text": "",
            "kind": "image", "asset_id": "preview-1", "source_anchor": {
                "asset_id": "asset-1", "page": 1, "paragraph_id": "img1", "bbox": None}}]}
        validate_coverage(doc, private, {"img1"})
        validate_source_anchors(doc, private, [source], {"asset-1", "preview-1"})
        private["unclassified"][0]["asset_id"] = "wrong"
        with self.assertRaisesRegex(ValueError, "可信原件资源"):
            validate_source_anchors(doc, private, [source], {"asset-1", "preview-1"})


if __name__ == "__main__":
    unittest.main()
