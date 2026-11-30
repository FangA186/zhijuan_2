"""Regression checks for the v2 parser boundary and answer/source isolation."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from services.template_documents.contracts import DocumentError, validate_document
from services.template_documents.validation import DocumentUnconfirmable, split_result, validate_confirmation
from services.template_documents.contracts import public_structure
from services.exam.template_structure import safe_template_structure
from services.template_documents.parse_service import source_chunks, merge_results
from services.template_documents.runtime import TemplateParserRuntime
from services.hermes_adapter.adapter import HermesDeepSeekAdapter
from reference_code.adapter_contract import RunRequest, RunResult
from tools.deepseek_json_contract import output_schema, prepare_strict_request


def document(score=100):
    anchor = {"asset_id": "asset-1", "page": 1, "paragraph_id": "p1", "bbox": None}
    block = {"id": "b1", "type": "text", "origin": "source", "text": "题干", "rows": None,
             "asset_id": None, "source_ids": ["s1"], "source_anchor": anchor}
    question = {"id": "q1", "number_label": "1", "kind": "short_answer", "score_x100": score,
        "blocks": [block], "material_ids": [], "children": [], "options": []}
    return {"schema_version": 2, "template_id": "t1", "source_kind": "upload",
        "document": {"id": "t1:doc", "title": "试卷", "duration_minutes": 60,
            "total_score_x100": score, "blocks": [], "source_ids": []},
        "sections": [{"id": "sec1", "title": "一、阅读", "score_x100": score,
            "blocks": [], "materials": [], "questions": [question]}],
        "assets": [{"id": "asset-1", "filename": "paper.pdf", "media_type": "application/pdf"}],
        "unresolved": [], "source_handling": [{"source_id": "s1", "disposition": "document",
            "teacher_acknowledged": False, "node_id": "q1", "reason": None}]}


class TemplateDocumentTests(unittest.TestCase):
    def test_document_source_content_not_just_ids_proves_coverage(self):
        doc = document()
        payload = {"document": doc, "answers": [], "unclassified": []}
        split_result(payload, {"s1"}, {"asset-1"})
        doc["sections"][0]["questions"][0]["blocks"] = []
        doc["document"]["source_ids"] = ["s1"]
        with self.assertRaises(DocumentUnconfirmable):
            split_result(payload, {"s1"}, {"asset-1"})

    def test_unknown_score_blocks_confirmation(self):
        doc = document(None)
        private = {"answers": [], "unclassified": []}
        with self.assertRaises(DocumentUnconfirmable):
            validate_confirmation(doc, {"complete": True}, {"city_code": "1"}, {"city_code": "1"},
                False, True, private, {"s1"})

    def test_unclassified_source_stays_private_and_blocks_confirmation(self):
        doc = document()
        doc["sections"][0]["questions"][0]["blocks"] = []
        doc["source_handling"][0].update(disposition="unclassified", node_id=None)
        doc["unresolved"] = [{"id": "issue1", "kind": "unclassified_source", "reason": "待核对",
                              "source_ids": ["s1"]}]
        private = {"answers": [], "unclassified": [{"source_id": "s1", "text": "答案区", "source_anchor":
            {"asset_id": "asset-1", "page": 1, "paragraph_id": "p1", "bbox": None}}]}
        split_result({"document": doc, **private}, {"s1"}, {"asset-1"})
        with self.assertRaises(DocumentUnconfirmable):
            validate_confirmation(doc, {"complete": True}, {"city_code": "1"}, {"city_code": "1"},
                False, True, private, {"s1"})

    def test_answer_disposition_cannot_be_satisfied_by_unclassified_private_text(self):
        doc = document()
        doc["sections"][0]["questions"][0]["blocks"] = []
        doc["source_handling"][0].update(disposition="answer", node_id=None)
        private = {"answers": [], "unclassified": [{"source_id": "s1", "text": "答案区"}]}
        payload = {"document": doc, **private}

        with self.assertRaises(DocumentUnconfirmable):
            split_result(payload, {"s1"}, {"asset-1"})

    def test_api_mounts_async_upload_and_draft_endpoints(self):
        from services.api.main import app
        paths = app.openapi()["paths"]
        self.assertIn("post", paths["/v1/exams/templates/upload"])
        self.assertIn("get", paths["/v1/exams/template-documents/{template_id}/draft"])
        self.assertIn("put", paths["/v1/exams/template-documents/{template_id}/draft"])
        self.assertIn("get", paths["/v1/exams/templates/{template_id}/answers"])
        self.assertIn("post", paths["/v1/exams/template-parse/jobs/{job_id}/adopt"])
        self.assertIn("post", paths["/v1/exams/template-parse/jobs/{job_id}/reconcile"])
        self.assertIn("get", paths["/v1/exams/templates/{template_id}/template-parse/jobs/latest"])

    def test_missing_template_draft_returns_404(self):
        from types import SimpleNamespace
        from fastapi import HTTPException, Response
        from services.api.routes import template_document_routes as routes

        with patch.object(routes, "_service", return_value=SimpleNamespace(get_draft=lambda *_: None)):
            with self.assertRaises(HTTPException) as raised:
                routes.get_draft("missing", Response())
        self.assertEqual(raised.exception.status_code, 404)

    def test_parse_job_status_exposes_availability_without_private_proposal(self):
        from types import SimpleNamespace
        from services.api.routes import template_document_routes as routes

        job = {"job_id": "j1", "template_id": "t1", "job_kind": "template_parse",
            "status": "COMPLETED", "proposal_available": True,
            "proposal": {"document": {"private": "never expose"}, "private": {"answers": ["secret"]}},
            "initial_parse_result": {"document": {"source": "hidden"},
                "private": {"answers": ["secret"]}, "source_revision": "hidden"}}
        with patch.object(routes, "ParseJobRepository", return_value=SimpleNamespace(get=lambda _job: job)):
            result = routes.get_parse_job("j1")

        self.assertTrue(result["proposal_available"])
        self.assertNotIn("proposal", result)
        self.assertNotIn("private", result)
        self.assertNotIn("initial_parse_result", result)

    def test_teacher_asset_read_includes_private_source_bundle_assets(self):
        from types import SimpleNamespace
        from services.template_search.service import TemplateService

        asset = {"asset_id": "preview-1", "storage_key": "t1/preview.png",
                 "filename": "preview.png", "media_type": "image/png", "role": "page_preview"}
        repo = SimpleNamespace(jobs=object())
        records = SimpleNamespace(read_asset=lambda *_args: None)
        source = SimpleNamespace(get_source_bundle=lambda _template_id: {"assets": [asset]})
        with patch("services.template_search.service.TemplateService._parts", return_value=(repo, records)), \
             patch("services.template_documents.repository.TemplateDocumentRepository", return_value=source), \
             patch("services.workbench.repository.WorkbenchRepository", return_value=SimpleNamespace(get_file_registration=lambda _: None)), \
             patch("services.template_search.storage.TemplateFileStore.read", return_value=b"derived-png"):
            found = TemplateService.read_asset("t1", "preview-1")

        self.assertEqual(found, (asset, b"derived-png"))

    def test_parser_has_its_own_strict_schema_and_unknown_role_fails(self):
        self.assertIn("properties", output_schema("template_parser"))
        self.assertIn("nodes", prepare_strict_request({"messages": [{"role": "system", "content": "Role: template_parser."}]} )["tools"][0]["function"]["parameters"]["properties"])
        with self.assertRaises(ValueError):
            output_schema("made_up_role")
        with self.assertRaises(ValueError):
            prepare_strict_request({"messages": [{"role": "system", "content": "Role: made_up_role."}]})

    def test_missing_anchor_only_allowed_for_teacher_content(self):
        doc = document()
        doc["sections"][0]["questions"][0]["blocks"][0].update(origin="teacher", source_anchor=None,
            source_ids=[], text="新增题干")
        doc["source_handling"] = [{"source_id": "s1", "disposition": "excluded",
            "teacher_acknowledged": True, "node_id": None, "reason": "原卷误识别"}]
        validate_document(doc, "t1", {"s1"}, {"asset-1"})

    def test_material_group_projection_flattens_leaf_slots(self):
        doc = document()
        q1 = doc["sections"][0]["questions"][0]
        q2 = {**q1, "id": "q2", "number_label": "2", "score_x100": 100, "blocks": []}
        parent = {**q1, "id": "group1", "kind": "material_group", "score_x100": 200,
                  "material_ids": ["mat1"], "children": [q1, q2], "blocks": []}
        doc["sections"][0]["questions"] = [parent]
        doc["sections"][0]["materials"] = [{"id": "mat1", "blocks": []}]
        doc["sections"][0]["score_x100"] = 200
        doc["document"]["total_score_x100"] = 200
        projected = public_structure(doc)["sections"][0]
        self.assertEqual(projected["question_type"], "material_group")
        self.assertEqual(projected["count"], 2)
        self.assertEqual(projected["material_groups"][0]["slot_ids"], ["q1", "q2"])
        safe_template_structure(public_structure(doc))

    def test_chunk_size_counts_serialized_source_metadata(self):
        items = [{"source_id": "s1", "text": "x" * 700, "asset_ref": "image-id"},
                 {"source_id": "s2", "text": "y" * 700, "asset_ref": "image-id"}]
        chunks = source_chunks(items, 1200)
        self.assertEqual(sum(map(len, chunks)), 2)
        self.assertEqual(len(chunks), 2)

    def test_parser_transport_is_distinct_and_role_routed(self):
        env = {"HERMES_API_BASE_URL": "http://author", "HERMES_API_KEY": "a",
               "HERMES_SOLVER_API_BASE_URL": "http://solver", "HERMES_SOLVER_API_KEY": "s",
               "HERMES_TEMPLATE_PARSER_API_BASE_URL": "http://parser", "HERMES_TEMPLATE_PARSER_API_KEY": "p"}
        with patch.dict("os.environ", env, clear=False):
            adapter = HermesDeepSeekAdapter()
            runtime = TemplateParserRuntime(adapter)
            runtime.require_isolated_profile()
            self.assertEqual(adapter._template_parser_transport.base_url, "http://parser")
            class Probe:
                def __init__(self, url):
                    self.base_url, self.api_key, self.called = url, "key", False
                def run_stage(self, request, emit, cancelled):
                    self.called = True
                    return RunResult("SUCCEEDED", {}, (), {}, None)
            author, solver, parser = Probe("http://author"), Probe("http://solver"), Probe("http://parser")
            adapter._transport, adapter._solver_transport, adapter._template_parser_transport = author, solver, parser
            request = RunRequest("parse-1", "deepseek", "model", "template_parser", {},
                "template_parse_result_v2", "", "", 1, "", "isolated-template-parser-no-tools")
            adapter.run_stage(request)
            self.assertTrue(parser.called)
            self.assertFalse(solver.called)
            for transport in (adapter._transport, adapter._solver_transport, adapter._template_parser_transport):
                if hasattr(transport, "client"):
                    transport.client.close()


if __name__ == "__main__":
    unittest.main()
