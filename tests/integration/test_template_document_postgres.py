"""Opt-in deterministic PostgreSQL/API/worker acceptance for template documents."""
from __future__ import annotations

import base64
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import psycopg
from fastapi.testclient import TestClient
from PIL import Image

from tests.test_template_document_boundaries import many_segment_bundle
from tests.template_document_pg_support import (FakeParser, TARGET_DB, assert_docx_asset_routes,
    assert_current_plan_invalidated, cleanup_test_state, confirm_template, prepared_bundle, synthetic_docx,
    set_current_plan,
    upload_and_assert_admission)


class TemplateDocumentPostgresIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if os.getenv("ZHIJUAN_RUN_TEMPLATE_PG_ACCEPTANCE") != "1":
            raise unittest.SkipTest("requires explicit dedicated template acceptance database")
        dsn = os.environ.get("DATABASE_URL", "")
        if not dsn or TARGET_DB not in dsn:
            raise RuntimeError("DATABASE_URL must point at the dedicated template acceptance database")
        cls._target_dsn = dsn
        cls._templates = []
        cls._temp = tempfile.TemporaryDirectory(prefix="template-pg-assets-")
        os.environ["ZHIJUAN_TEMPLATE_STORE_DIR"] = cls._temp.name
        from services.template_search import storage
        cls._store_patch = patch.object(storage, "STORE_DIR", Path(cls._temp.name))
        cls._store_patch.start()
        cls._raw_connect = psycopg.connect

        def checked_connect(*args, **kwargs):
            connection = cls._raw_connect(*args, **kwargs)
            actual = connection.execute("SELECT current_database()").fetchone()[0]
            if actual != TARGET_DB:
                connection.close()
                raise AssertionError("template integration connected to the wrong database")
            connection.commit()
            return connection

        cls._connect_patch = patch.object(psycopg, "connect", side_effect=checked_connect)
        cls._connect_patch.start()
        with cls._connect() as conn:
            cls._baseline_current_selection = conn.execute(
                "SELECT selection_key,confirmation_id,snapshot FROM exam_template_current_selection WHERE selection_key='current'").fetchone()
            cls._baseline_current_job = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE exam_id='current'").fetchone()
        from services.api.settings import settings
        settings.template_store_dir = cls._temp.name
        from services.api.main import app
        cls._client = TestClient(app)
        cls._patchers = [
            patch("services.template_documents.service.validate_region", side_effect=lambda x: x),
            patch("services.template_documents.service.validate_search_context", side_effect=lambda x: x),
            patch("services.template_documents.service.validate_search_purpose", side_effect=lambda x: x),
        ]
        for item in cls._patchers:
            item.start()
        image = Image.new("RGB", (8, 8), "white")
        import io
        out = io.BytesIO(); image.save(out, format="PNG")
        cls._png = out.getvalue()
        cls._bundle_patch = patch("services.template_documents.source_bundle.prepare_source_bundle",
            side_effect=lambda prepared, template_id, store: prepared_bundle(prepared, template_id, store, cls._png))
        cls._bundle_patch.start()

    @classmethod
    def _connect(cls):
        return psycopg.connect(cls._target_dsn)

    def _upload(self, filename="synthetic.png", content=None):
        return upload_and_assert_admission(self, filename, content or self._png)

    def test_docx_uses_teacher_readable_derived_pdf_asset(self):
        content = synthetic_docx()
        accepted = self._upload("synthetic.docx", content)
        self._run(accepted["parse_job_id"], FakeParser())
        draft = self._client.get(f"/v1/exams/template-documents/{accepted['template_id']}/draft").json()
        assert_docx_asset_routes(self._client, accepted["template_id"], draft, content, self._png)

    def _run(self, job_id, fake):
        from services.template_documents.worker import run_parse_job
        run_parse_job(job_id, runtime=fake)

    def test_async_upload_parse_cas_late_adopt_cancel_failure_and_asset_reads(self):
        first = self._upload()
        self._run(first["parse_job_id"], FakeParser())
        status = self._client.get(f"/v1/exams/template-parse/jobs/{first['parse_job_id']}").json()
        self.assertEqual(status["status"], "COMPLETED", status.get("error"))
        self.assertEqual(status["planned_calls"], 1)
        self.assertEqual(status["max_calls"], 32)
        draft = self._client.get(f"/v1/exams/template-documents/{first['template_id']}/draft")
        self.assertEqual(draft.status_code, 200)
        self.assertNotIn("答案：42", draft.text)
        original_id = draft.json()["document"]["assets"][0]["id"]
        self.assertEqual(draft.json()["asset_details"][original_id]["page_urls"][0]["url"],
                         f"/v1/exams/templates/{first['template_id']}/assets/{original_id}")
        private = self._client.get(f"/v1/exams/templates/{first['template_id']}/answers?draft_version=2")
        self.assertEqual(private.status_code, 200)
        self.assertEqual(private.json()["answers"][0]["blocks"][0]["text"], "答案：42")
        stale = self._client.put(f"/v1/exams/template-documents/{first['template_id']}/draft",
            headers={"If-Match": '"1"'}, json={"draft_version": 1, "document": draft.json()["document"]})
        self.assertEqual(stale.status_code, 409)
        original = self._client.get(f"/v1/exams/templates/{first['template_id']}/assets/{original_id}")
        self.assertEqual(original.content, self._png)

        confirm_template(self._client, first["template_id"], 2)
        set_current_plan(self, f"plan-{first['template_id']}")
        late_response = self._client.post(f"/v1/exams/templates/{first['template_id']}/reparse",
            headers={"Idempotency-Key": f"reparse-{first['template_id']}"}, json={"base_draft_version": 2})
        self.assertEqual(late_response.status_code, 202, late_response.text)
        late = late_response.json()
        started, release = threading.Event(), threading.Event()
        worker = threading.Thread(target=self._run, args=(late["parse_job_id"], FakeParser(release, started)))
        worker.start(); self.assertTrue(started.wait(20))
        local_response = self._client.get(f"/v1/exams/template-documents/{late['template_id']}/draft")
        local = local_response.json()
        local["document"]["document"]["title"] = "教师草稿"
        saved = self._client.put(f"/v1/exams/template-documents/{late['template_id']}/draft",
            headers={"If-Match": local_response.headers["ETag"]},
            json={"draft_version": local["draft_version"], "document": local["document"]})
        self.assertEqual(saved.status_code, 200)
        assert_current_plan_invalidated(self)
        release.set(); worker.join(20); self.assertFalse(worker.is_alive())
        late_status = self._client.get(f"/v1/exams/template-parse/jobs/{late['parse_job_id']}").json()
        self.assertTrue(late_status["proposal_available"])
        self.assertNotIn("proposal", late_status)
        confirm_template(self._client, first["template_id"], 3)
        set_current_plan(self, f"plan-after-confirm-{first['template_id']}")
        wrong_etag = self._client.post(f"/v1/exams/template-parse/jobs/{late['parse_job_id']}/adopt",
            headers={"If-Match": '"2"'}, json={"draft_version": 2})
        self.assertEqual(wrong_etag.status_code, 409)
        adopted = self._client.post(f"/v1/exams/template-parse/jobs/{late['parse_job_id']}/adopt",
            headers={"If-Match": '"3"'}, json={"draft_version": 3})
        self.assertEqual(adopted.status_code, 200, adopted.text)
        self.assertEqual(adopted.json()["draft_version"], 4)
        self.assertEqual(adopted.json()["document"]["document"]["title"], "集成试卷")
        self.assertFalse(self._client.get(f"/v1/exams/template-parse/jobs/{late['parse_job_id']}").json()["proposal_available"])
        with self._connect() as conn:
            initial = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s",
                (late["parse_job_id"],)).fetchone()[0]["initial_parse_result"]
        self.assertEqual(initial["draft_version"], 2)
        assert_current_plan_invalidated(self)
        with self._connect() as conn:
            confirmed_version = conn.execute("SELECT confirmed_template_version FROM exam_template_document_drafts WHERE template_id=%s",
                                             (first["template_id"],)).fetchone()[0]
            self.assertIsNone(confirmed_version)

        cancelled = self._upload()
        started, release = threading.Event(), threading.Event()
        worker = threading.Thread(target=self._run, args=(cancelled["parse_job_id"], FakeParser(release, started)))
        worker.start(); self.assertTrue(started.wait(20))
        response = self._client.post(f"/v1/exams/template-parse/jobs/{cancelled['parse_job_id']}/cancel")
        self.assertEqual(response.json()["status"], "RECONCILING")
        release.set(); worker.join(20); self.assertFalse(worker.is_alive())
        cancelled_status = self._client.get(f"/v1/exams/template-parse/jobs/{cancelled['parse_job_id']}").json()
        self.assertEqual(cancelled_status["status"], "COMPLETED")
        self.assertTrue(cancelled_status["proposal_available"])
        self.assertEqual(self._client.get(f"/v1/exams/template-documents/{cancelled['template_id']}/draft").json()["draft_version"], 1)

        failed = self._upload()
        self._run(failed["parse_job_id"], FakeParser(malformed=True))
        failed_status = self._client.get(f"/v1/exams/template-parse/jobs/{failed['parse_job_id']}").json()
        self.assertEqual(failed_status["status"], "FAILED")
        self.assertNotIn("答案：42", failed_status["error"])
        failed_draft = self._client.get(f"/v1/exams/template-documents/{failed['template_id']}/draft").json()
        self.assertEqual(failed_draft["draft_version"], 1)
        failed_asset = failed_draft["document"]["assets"][0]["id"]
        self.assertEqual(self._client.get(f"/v1/exams/templates/{failed['template_id']}/assets/{failed_asset}").content,
                         self._png)

    def test_compact_input_cap_rejects_before_parser_invocation(self):
        accepted = self._upload()
        called = []
        class NeverParser:
            def require_isolated_profile(self): return None
            def parse_chunk(self, *_args): called.append(True)
        with patch("services.template_documents.source_bundle.prepare_source_bundle", side_effect=many_segment_bundle):
            self._run(accepted["parse_job_id"], NeverParser())
        status = self._client.get(f"/v1/exams/template-parse/jobs/{accepted['parse_job_id']}").json()
        self.assertIsNone(status["planned_calls"])
        self.assertIn("拆分原卷", status["error"])
        self.assertEqual(called, [])

    @classmethod
    def tearDownClass(cls):
        cleanup_test_state(cls)


if __name__ == "__main__":
    unittest.main()
