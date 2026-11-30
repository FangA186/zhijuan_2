"""Public parser labels cannot carry text from answer-only sources."""
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from services.template_documents.parse_mapping import compact_source_input, hydrate_mapping
from services.template_documents.parse_mapping_issues import add_mapping_issues
from services.template_documents.validation import DocumentUnconfirmable, validate_confirmation
from tests.test_template_documents import document


class TemplateParseMapSafetyTests(unittest.TestCase):
    def test_initial_parse_snapshot_is_not_in_public_job_response(self):
        from services.api.routes import template_document_routes as routes
        job = {"job_id": "j1", "template_id": "t1", "job_kind": "template_parse",
            "status": "COMPLETED", "initial_parse_result": {"private": {"answers": ["hidden"]}}}
        with patch.object(routes, "ParseJobRepository", return_value=SimpleNamespace(get=lambda _id: job)):
            result = routes.get_parse_job("j1")
        self.assertNotIn("initial_parse_result", result)

    def test_missing_section_score_gets_a_field_review_issue(self):
        doc = {"document": {"id": "t1:document", "blocks": [], "source_ids": []}, "unresolved": []}
        mapping = {"document_title": "试卷", "duration_minutes": 60, "total_score_x100": 100,
            "nodes": [{"id": "sec1", "kind": "section", "title": "一、阅读", "score_x100": None,
                "source_ids": []}]}
        add_mapping_issues(doc, mapping, {}, {})
        self.assertEqual(doc["unresolved"][0]["node_id"], "sec1")
        self.assertEqual(doc["unresolved"][0]["field"], "score_x100")

    def test_section_score_must_be_explicit_before_server_confirmation(self):
        doc = document(100)
        private = {"answers": [], "unclassified": []}
        doc["sections"][0]["score_x100"] = None
        with self.assertRaises(DocumentUnconfirmable):
            validate_confirmation(doc, {"complete": True}, {"city_code": "1"}, {"city_code": "1"},
                False, True, private, {"s1"})
        doc["sections"][0]["score_x100"] = 100
        validate_confirmation(doc, {"complete": True}, {"city_code": "1"}, {"city_code": "1"},
            False, True, private, {"s1"})

    def test_answer_text_cannot_be_used_as_public_document_title(self):
        source = [{"source_id": "s1", "asset_id": "asset-1", "page": 1,
            "paragraph_id": "p1", "text": "题干", "kind": "text"},
            {"source_id": "s2", "asset_id": "asset-1", "page": 1,
             "paragraph_id": "p2", "text": "答案：42", "kind": "text"}]
        _compact, aliases = compact_source_input(source, "t1")
        mapping = {"schema_version": 1, "template_id": "t1", "document_title": "答案：42",
            "duration_minutes": 60, "total_score_x100": 100, "document_source_ids": [],
            "nodes": [{"id": "sec1", "kind": "section", "parent_id": None, "order": 0,
                "title": "一、阅读", "label": "", "question_kind": None, "score_x100": 100,
                "material_ids": [], "source_ids": ["s001"], "math_source_ids": []},
                {"id": "q1", "kind": "question", "parent_id": "sec1", "order": 0,
                "title": "", "label": "1", "question_kind": "short_answer", "score_x100": 100,
                "material_ids": [], "source_ids": [], "math_source_ids": []}],
            "answer_sources": [{"question_id": "q1", "source_ids": ["s002"], "math_source_ids": []}],
            "unclassified_source_ids": []}
        result = hydrate_mapping(mapping, source, aliases, [], "t1")
        self.assertEqual(result["document"]["document"]["title"], "")
        self.assertNotIn("答案：42", str(result["document"]))
        self.assertEqual(result["answers"][0]["blocks"][0]["text"], "答案：42")

    def test_answer_only_text_is_removed_from_all_hydrated_labels(self):
        source = [{"source_id": "s1", "text": "题干", "kind": "text"},
                  {"source_id": "s2", "text": "答案专用内容", "kind": "text"}]
        _compact, aliases = compact_source_input(source, "t1")
        mapping = {"schema_version": 1, "template_id": "t1", "document_title": "答案专用内容",
            "duration_minutes": 60, "total_score_x100": 100, "document_source_ids": [],
            "nodes": [
                {"id": "sec1", "kind": "section", "parent_id": None, "order": 0,
                 "title": "答案专用内容", "label": "", "question_kind": None, "score_x100": 100,
                 "material_ids": [], "source_ids": [], "math_source_ids": []},
                {"id": "q1", "kind": "question", "parent_id": "sec1", "order": 0,
                 "title": "", "label": "答案专用内容", "question_kind": "single_choice", "score_x100": 100,
                 "material_ids": [], "source_ids": ["s001"], "math_source_ids": []},
                {"id": "o1", "kind": "option", "parent_id": "q1", "order": 0,
                 "title": "", "label": "答案专用内容", "question_kind": None, "score_x100": None,
                 "material_ids": [], "source_ids": [], "math_source_ids": []}],
            "answer_sources": [{"question_id": "q1", "source_ids": ["s002"], "math_source_ids": []}],
            "unclassified_source_ids": []}
        result = hydrate_mapping(mapping, source, aliases, [], "t1")
        self.assertNotIn("答案专用内容", str(result["document"]))
        self.assertEqual(result["answers"][0]["blocks"][0]["text"], "答案专用内容")


if __name__ == "__main__":
    unittest.main()
