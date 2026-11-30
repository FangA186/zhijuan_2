"""Persisted parser reconciliation uses existing native run IDs and never POSTs."""
import json

from reference_code.adapter_contract import RunResult
from services.template_documents.reconciliation import reconcile_template_parse_job
from tests.integration.test_template_document_postgres import TemplateDocumentPostgresIntegrationTests


class FakeReconciler:
    def __init__(self, outcome="SUCCEEDED"):
        self.outcome = outcome
        self.get_calls = []
        self.post_calls = 0

    def require_isolated_profile(self):
        return None

    def rebuild_reconcile_request(self, job, index, segments):
        return {"task_ref": f"template-parser-{job['job_id']}-{index}",
            "source_count": len(segments)}

    def reconcile_chunk(self, job_id, index, run_id, *, request, timeout):
        self.get_calls.append((job_id, index, run_id, request, timeout))
        if self.outcome == "UNKNOWN":
            return RunResult("UNKNOWN", None, (), {}, "HERMES_RECONCILIATION_PENDING")
        if self.outcome == "FAILED":
            return RunResult("FAILED", None, (), {"input_tokens": 9, "output_tokens": 11,
                "total_tokens": 20}, "HERMES_OUTPUT_TRUNCATED")
        return RunResult("SUCCEEDED", mapping(self.job_template_id, self.aliases), (),
            {"input_tokens": 9, "output_tokens": 11, "total_tokens": 20}, None)


def mapping(template_id, aliases):
    return {"schema_version": 1, "template_id": template_id, "document_title": "集成试卷",
        "duration_minutes": 30, "total_score_x100": 100, "document_source_ids": [],
        "nodes": [{"id": "sec1", "kind": "section", "parent_id": None, "order": 0,
            "title": "一、阅读", "label": "", "question_kind": None, "score_x100": 100,
            "material_ids": [], "source_ids": [], "math_source_ids": []},
            {"id": "q1", "kind": "question", "parent_id": "sec1", "order": 0,
             "title": "", "label": "1", "question_kind": "short_answer", "score_x100": 100,
             "material_ids": [], "source_ids": [aliases[0]], "math_source_ids": []}],
        "answer_sources": [{"question_id": "q1", "source_ids": [aliases[1]], "math_source_ids": []}],
        "unclassified_source_ids": []}


class TemplateReconciliationPostgresTests(TemplateDocumentPostgresIntegrationTests):
    def _prepare_reconciling_job(self, stop_requested=False, legacy_snapshot=False):
        accepted = self._upload()
        with self._connect() as conn, conn.transaction():
            original = conn.execute("SELECT snapshot->'file_refs' FROM exam_template_versions WHERE template_id=%s AND template_version=1",
                (accepted["template_id"],)).fetchone()[0][0]
            source_revision = conn.execute("SELECT source_revision FROM exam_template_document_sources WHERE template_id=%s",
                (accepted["template_id"],)).fetchone()[0]
            segments = [
                {"source_id": "s1", "asset_id": original["asset_id"], "page": 1,
                 "paragraph_id": "p1", "bbox": None, "kind": "text", "asset_ref": None,
                 "text": "集成试卷 一、阅读 第1题：题干"},
                {"source_id": "s2", "asset_id": original["asset_id"], "page": 1,
                 "paragraph_id": "p2", "bbox": None, "kind": "text", "asset_ref": None,
                 "text": "答案：42"}]
            bundle = {"schema_version": 1, "assets": [original], "errors": [], "complete": True,
                "manual_check_required": True, "pages": [{"asset_id": original["asset_id"],
                    "page": 1, "preview_asset_id": original["asset_id"], "width": 8,
                    "height": 8, "source_ids": ["s1", "s2"]}], "segments": segments}
            conn.execute("UPDATE exam_template_document_sources SET source_bundle=%s::jsonb WHERE template_id=%s",
                (json.dumps(bundle, ensure_ascii=False), accepted["template_id"]))
            if legacy_snapshot:
                row = conn.execute("SELECT snapshot FROM exam_template_versions WHERE template_id=%s AND template_version=1",
                    (accepted["template_id"],)).fetchone()
                snapshot = row[0]
                snapshot.pop("source_revision", None)
                conn.execute("UPDATE exam_template_versions SET snapshot=%s::jsonb WHERE template_id=%s AND template_version=1",
                    (json.dumps(snapshot), accepted["template_id"]))
            row = conn.execute("SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                (accepted["parse_job_id"],)).fetchone()
            job = row[1]
            job.update(status="RECONCILING", stage="reconciling", version=job["version"] + 1,
                planned_calls=1, chunk_count=1, hermes_chunk_index=0,
                hermes_run_id="run_persisted_1", run_ids=["run_persisted_1"], stop_requested=stop_requested)
            conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                (json.dumps(job), row[0]))
        return accepted["template_id"], accepted["parse_job_id"], segments

    def test_success_after_restart_gets_old_run_and_hydrates_current_source(self):
        template_id, job_id, segments = self._prepare_reconciling_job(legacy_snapshot=True)
        runtime = FakeReconciler()
        runtime.job_template_id, runtime.aliases = template_id, ["s001", "s002"]
        before = self._client.get(f"/v1/exams/templates/{template_id}/template-parse/jobs/latest").json()
        outbox_before = self._outbox_count(job_id)
        result = reconcile_template_parse_job(job_id, runtime=runtime, timeout=1)
        self.assertEqual(result["status"], "COMPLETED", {key: result.get(key) for key in ("error_code", "error", "reconcile_attempts")})
        self.assertEqual(runtime.get_calls[0][2], "run_persisted_1")
        self.assertEqual(runtime.get_calls[0][4], 1)
        self.assertEqual(runtime.post_calls, 0)
        self.assertEqual(self._outbox_count(job_id), outbox_before)
        draft = self._client.get(f"/v1/exams/template-documents/{template_id}/draft").json()
        private = self._client.get(f"/v1/exams/templates/{template_id}/answers?draft_version=2").json()
        self.assertEqual(draft["draft_version"], 2)
        self.assertEqual(private["answers"][0]["blocks"][0]["text"], "答案：42")

    def test_unknown_remains_reconciling_until_explicit_or_scheduled_recheck(self):
        _template_id, job_id, _segments = self._prepare_reconciling_job()
        runtime = FakeReconciler("UNKNOWN")
        result = reconcile_template_parse_job(job_id, runtime=runtime, timeout=1)
        self.assertEqual(result["status"], "RECONCILING")
        self.assertTrue(result["next_reconcile_at"])
        self.assertEqual(runtime.post_calls, 0)

    def test_known_failure_settles_usage_and_does_not_retry(self):
        _template_id, job_id, _segments = self._prepare_reconciling_job()
        runtime = FakeReconciler("FAILED")
        result = reconcile_template_parse_job(job_id, runtime=runtime, timeout=1)
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["usage_status"], "reported")
        self.assertEqual(result["usage_runs"][0]["total_tokens"], 20)
        self.assertEqual(runtime.post_calls, 0)

    def test_cancelled_late_success_is_kept_as_private_proposal(self):
        template_id, job_id, _segments = self._prepare_reconciling_job(stop_requested=True)
        runtime = FakeReconciler()
        runtime.job_template_id, runtime.aliases = template_id, ["s001", "s002"]
        result = reconcile_template_parse_job(job_id, runtime=runtime, timeout=1)
        self.assertEqual(result["status"], "COMPLETED", {key: result.get(key) for key in ("error_code", "error", "reconcile_attempts")})
        self.assertTrue(result["proposal_available"])
        draft = self._client.get(f"/v1/exams/template-documents/{template_id}/draft").json()
        self.assertEqual(draft["draft_version"], 1)

    def test_changed_authoritative_source_revision_fails_before_native_get(self):
        template_id, job_id, _segments = self._prepare_reconciling_job()
        with self._connect() as conn:
            conn.execute("UPDATE exam_template_document_sources SET source_revision='changed' WHERE template_id=%s",
                (template_id,))
        runtime = FakeReconciler()
        result = reconcile_template_parse_job(job_id, runtime=runtime, timeout=1)
        self.assertEqual(result["status"], "FAILED")
        self.assertEqual(result["error_code"], "TEMPLATE_SOURCE_REVISION_CHANGED")
        self.assertEqual(runtime.get_calls, [])

    def _outbox_count(self, job_id):
        with self._connect() as conn:
            return conn.execute("SELECT count(*) FROM generation_job_outbox WHERE job_id=%s", (job_id,)).fetchone()[0]


if __name__ == "__main__":
    import unittest
    unittest.main()
