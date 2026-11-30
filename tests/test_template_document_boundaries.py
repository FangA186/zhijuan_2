"""Trust-boundary checks for parser output and public asset projection."""
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

import jsonschema

from services.template_documents.contracts import validate_document
from services.template_documents.jobs import MAX_PARSER_CALLS, PARSER_CALL_TIMEOUT_SECONDS, deadline_for_calls
from services.template_documents.service import TemplateDocumentService
from services.template_documents.validation import DocumentUnconfirmable, split_result
from services.hermes_adapter.schema_validator import SchemaValidationError, validate_template_parse_mapping
from services.template_documents.parse_mapping import compact_source_input, hydrate_mapping
from services.template_documents.runtime import TemplateParserRuntime
from tools.deepseek_json_contract import output_schema
from tests.test_template_documents import document


def many_segment_bundle(prepared, template_id, file_store):
    original = prepared[0]["original_ref"]
    segments = [{"source_id": f"s{index}", "asset_id": original["asset_id"], "page": 1,
        "paragraph_id": f"p{index}", "bbox": None, "text": "字" * 1400,
        "kind": "text", "asset_ref": None} for index in range(33)]
    return {"schema_version": 1, "assets": [original], "errors": [], "complete": True,
        "manual_check_required": True, "pages": [{"asset_id": original["asset_id"], "page": 1,
        "preview_asset_id": original["asset_id"], "width": 8, "height": 8}], "segments": segments}


class TemplateDocumentBoundaryTests(unittest.TestCase):
    def test_latest_parse_job_returns_404_when_template_has_no_parse_history(self):
        from types import SimpleNamespace
        from fastapi import HTTPException
        from services.api.routes import template_document_routes as routes

        with patch.object(routes, "ParseJobRepository", return_value=SimpleNamespace(latest_for_template=lambda _: None)):
            with self.assertRaises(HTTPException) as raised:
                routes.get_latest_template_parse_job("no-history")
        self.assertEqual(raised.exception.status_code, 404)

    def test_explicit_reconcile_endpoint_returns_public_job_metadata_only(self):
        from services.api.routes import template_document_routes as routes
        job = {"job_id": "j1", "template_id": "t1", "status": "RECONCILING",
            "stage": "reconciling", "version": 3, "proposal": {"private": "hidden"},
            "usage_runs": [{"total_tokens": 20}], "reconcile_attempts": 2}
        with patch.object(routes, "reconcile_template_parse_job", return_value=job):
            public = routes.recheck_parse_job("j1")
        self.assertEqual(public["status"], "RECONCILING")
        self.assertEqual(public["usage"][0]["total_tokens"], 20)
        self.assertNotIn("proposal", public)

    def test_global_mapping_deadline_uses_single_360_second_call_under_hard_cap(self):
        start = datetime(2026, 10, 9, tzinfo=timezone.utc)
        deadline = datetime.fromisoformat(deadline_for_calls(start.isoformat(), 1))
        self.assertEqual(PARSER_CALL_TIMEOUT_SECONDS, 360)
        self.assertEqual((deadline - start).total_seconds(), 1 * 360 + 360)
        self.assertEqual(MAX_PARSER_CALLS, 32)

    def test_empty_draft_projects_source_asset_id_to_document_asset_id(self):
        draft = TemplateDocumentService._empty_document("t1", [{"asset_id": "asset-1",
            "filename": "paper.pdf", "media_type": "application/pdf", "role": "original"}])
        validate_document(draft, "t1", set(), {"asset-1"})
        self.assertEqual(draft["assets"][0]["id"], "asset-1")
        self.assertNotIn("storage_key", draft["assets"][0])

    def test_docx_original_exposes_derived_pdf_page_urls(self):
        class Repository:
            def get_draft(self, _template_id): return {"draft_version": 1, "document": {}}
            def get_source_snapshot(self, _template_id): return None
            def get_source_bundle(self, _template_id): return {
                "assets": [
                    {"asset_id": "original", "storage_key": "private/docx", "filename": "paper.docx",
                     "media_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "role": "original"},
                    {"asset_id": "pdf", "source_asset_id": "original", "storage_key": "private/pdf",
                     "filename": "paper.pdf", "media_type": "application/pdf", "role": "document_pdf"},
                    {"asset_id": "preview", "storage_key": "private/png", "filename": "page.png",
                     "media_type": "image/png", "role": "page_preview"}],
                "pages": [{"asset_id": "pdf", "page": 1, "preview_asset_id": "preview"}]}

        draft = TemplateDocumentService(repository=Repository(), jobs=object(), file_store=object()).get_draft("t1")
        detail = draft["asset_details"]["original"]
        self.assertEqual(detail["page_urls"][0]["url"],
                         "/v1/exams/templates/t1/assets/pdf/pages/1")
        self.assertEqual(draft["asset_details"]["pdf"]["source_asset_id"], "original")
        self.assertNotIn("storage_key", detail)

    def test_image_original_page_url_uses_teacher_asset_route(self):
        class Repository:
            def get_draft(self, _template_id): return {"draft_version": 1, "document": {}}
            def get_source_snapshot(self, _template_id): return None
            def get_source_bundle(self, _template_id): return {
                "assets": [{"asset_id": "image", "storage_key": "private/image.png", "filename": "page.png",
                    "media_type": "image/png", "role": "original"}],
                "pages": [{"asset_id": "image", "page": 1, "preview_asset_id": "image"}]}

        draft = TemplateDocumentService(repository=Repository(), jobs=object(), file_store=object()).get_draft("t1")
        self.assertEqual(draft["asset_details"]["image"]["page_urls"][0]["url"],
                         "/v1/exams/templates/t1/assets/image")

    def test_parser_must_retain_source_text_not_only_source_id(self):
        with self.assertRaises(DocumentUnconfirmable):
            split_result({"document": document(), "answers": [], "unclassified": []},
                {"s1"}, {"asset-1"}, [{"source_id": "s1", "asset_id": "asset-1", "page": 1,
                    "paragraph_id": "p1", "text": "题干缺失原文内容"}])

    def test_parser_source_anchor_must_match_segment(self):
        with self.assertRaises(DocumentUnconfirmable):
            split_result({"document": document(), "answers": [], "unclassified": []},
                {"s1"}, {"asset-1"}, [{"source_id": "s1", "asset_id": "asset-2", "page": 1,
                    "paragraph_id": "p1", "text": "题干"}])

    def test_unclassified_private_text_anchor_must_match_segment(self):
        doc = document()
        doc["sections"][0]["questions"][0]["blocks"] = []
        doc["source_handling"][0].update(disposition="unclassified", node_id=None)
        private = {"answers": [], "unclassified": [{"source_id": "s1", "text": "题干",
            "source_anchor": {"asset_id": "asset-2", "page": 1, "paragraph_id": "p1", "bbox": None}}]}
        with self.assertRaises(DocumentUnconfirmable):
            split_result({"document": doc, **private}, {"s1"}, {"asset-1"},
                [{"source_id": "s1", "asset_id": "asset-1", "page": 1, "paragraph_id": "p1", "text": "题干"}])

    def test_native_schema_requires_compact_mapping_without_source_body(self):
        schema = output_schema("template_parser")
        jsonschema.Draft202012Validator.check_schema(schema)
        required = set(schema["required"])
        self.assertTrue({"schema_version", "template_id", "nodes", "document_source_ids",
                         "answer_sources", "unclassified_source_ids"}.issubset(required))
        with self.assertRaises(SchemaValidationError):
            validate_template_parse_mapping({"document": {"sections": []}})

    def test_single_global_mapping_hydrates_exact_document_and_private_answer(self):
        source = [
            {"source_id": "s1", "asset_id": "asset-1", "page": 1, "paragraph_id": "p1", "text": "题干"},
            {"source_id": "s2", "asset_id": "asset-1", "page": 1, "paragraph_id": "p2", "text": "答案：42"},
        ]
        compact, aliases = compact_source_input(source, "t1")
        self.assertEqual([item["source_id"] for item in compact], ["s001", "s002"])
        mapping = {"schema_version": 1, "template_id": "t1", "document_title": "试卷",
            "duration_minutes": 60, "total_score_x100": 100, "document_source_ids": [],
            "nodes": [
                {"id": "sec1", "kind": "section", "parent_id": None, "order": 0,
                 "title": "一、阅读", "label": "", "question_kind": None, "score_x100": 100,
                 "material_ids": [], "source_ids": [], "math_source_ids": []},
                {"id": "q1", "kind": "question", "parent_id": "sec1", "order": 0,
                 "title": "", "label": "1", "question_kind": "short_answer", "score_x100": 100,
                 "material_ids": [], "source_ids": ["s001"], "math_source_ids": []}],
            "answer_sources": [{"question_id": "q1", "source_ids": ["s002"], "math_source_ids": []}],
            "unclassified_source_ids": []}
        hydrated = hydrate_mapping(mapping, source, aliases, [{"asset_id": "asset-1",
            "filename": "paper.png", "media_type": "image/png", "role": "original"}], "t1")
        document_out, private = split_result(hydrated, {"s1", "s2"}, {"asset-1"}, source)
        self.assertEqual(len(document_out["sections"][0]["questions"]), 1)
        self.assertEqual(document_out["sections"][0]["questions"][0]["blocks"][0]["text"], "题干")
        self.assertEqual(private["answers"][0]["blocks"][0]["text"], "答案：42")

    def test_runtime_attaches_exact_schema_and_shape_outside_source_budget(self):
        class Probe:
            def run_stage(self, request, *_args):
                self.request = request
                return None

        probe = Probe()
        runtime = TemplateParserRuntime(probe)
        with patch.object(runtime, "require_isolated_profile"), patch.dict(
                "os.environ", {"ZHIJUAN_TEMPLATE_PARSER_MODEL_ID": "deepseek-v4-pro"}):
            runtime.parse_chunk({"job_id": "job", "template_id": "t1", "deadline_utc": ""}, 0,
                [{"source_id": "s1", "asset_id": "a1", "page": 1, "paragraph_id": "p1",
                  "text": "题干", "kind": "text", "asset_ref": None}], lambda _: None, lambda: False)
        payload = probe.request.input_payload["input"]
        self.assertEqual(probe.request.schema_name, "template_parse_map_v1")
        self.assertEqual(probe.request.model_id, "deepseek-v4-pro")
        self.assertEqual(payload["output_shape_example"]["nodes"], [])
        self.assertEqual(payload["output_shape_example"]["answer_sources"], [])
        self.assertEqual(payload["source_segments"][0], {"source_id": "s1", "kind": "text", "text": "题干"})

    def test_private_answer_cannot_reference_unknown_source(self):
        answer = {"question_id": "q1", "source_ids": ["missing"], "blocks": [
            {"type": "text", "text": "private answer"}]}
        with self.assertRaises(DocumentUnconfirmable):
            split_result({"document": document(), "answers": [answer], "unclassified": []},
                         {"s1"}, {"asset-1"})

    def test_parser_cannot_claim_teacher_created_blocks_or_acknowledgements(self):
        doc = document()
        doc["sections"][0]["questions"][0]["blocks"].append({"id": "teacher-block",
            "type": "text", "origin": "teacher", "text": "模型新增内容", "rows": None,
            "asset_id": None, "source_ids": [], "source_anchor": None})
        doc["source_handling"][0]["teacher_acknowledged"] = True
        with self.assertRaises(DocumentUnconfirmable):
            split_result({"document": doc, "answers": [], "unclassified": []},
                         {"s1"}, {"asset-1"})


if __name__ == "__main__":
    unittest.main()
