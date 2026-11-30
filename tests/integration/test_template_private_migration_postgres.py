"""Dedicated-PostgreSQL draft/private-version migration acceptance."""
import json

from tests.integration.test_template_document_postgres import TemplateDocumentPostgresIntegrationTests
from tests.template_document_pg_support import FakeParser


class TemplatePrivateMigrationPostgresTests(TemplateDocumentPostgresIntegrationTests):
    def test_initial_ai_parse_snapshot_survives_teacher_draft_replacement(self):
        accepted = self._upload()
        self._run(accepted["parse_job_id"], FakeParser())
        public = self._client.get(f"/v1/exams/template-parse/jobs/{accepted['parse_job_id']}").json()
        self.assertNotIn("initial_parse_result", public)
        with self._connect() as conn:
            job = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s",
                (accepted["parse_job_id"],)).fetchone()[0]
            draft_version, document = conn.execute("SELECT draft_version,document FROM exam_template_document_drafts WHERE template_id=%s",
                (accepted["template_id"],)).fetchone()
            private = conn.execute("SELECT answers FROM exam_template_private_answers WHERE template_id=%s AND draft_version=%s",
                (accepted["template_id"], draft_version)).fetchone()[0]
        initial = job["initial_parse_result"]
        self.assertEqual(initial["source_revision"], job["source_revision"])
        self.assertEqual(initial["draft_version"], draft_version)
        self.assertEqual(initial["output_draft_version"], draft_version)
        self.assertEqual(initial["document"], document)
        self.assertEqual(initial["private"], private)

        current = self._client.get(f"/v1/exams/template-documents/{accepted['template_id']}/draft")
        edited = current.json()["document"]
        edited["document"]["title"] = "教师编辑后的标题"
        saved = self._client.put(f"/v1/exams/template-documents/{accepted['template_id']}/draft",
            headers={"If-Match": current.headers["ETag"]},
            json={"draft_version": current.json()["draft_version"], "document": edited})
        self.assertEqual(saved.status_code, 200, saved.text)
        with self._connect() as conn:
            after = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s",
                (accepted["parse_job_id"],)).fetchone()[0]["initial_parse_result"]
        self.assertEqual(after, initial)

    def test_section_score_null_is_api_blocked_until_teacher_enters_explicit_score(self):
        accepted = self._upload()
        self._run(accepted["parse_job_id"], FakeParser())
        current = self._client.get(f"/v1/exams/template-documents/{accepted['template_id']}/draft")
        document = current.json()["document"]
        document["sections"][0]["score_x100"] = None
        saved = self._client.put(f"/v1/exams/template-documents/{accepted['template_id']}/draft",
            headers={"If-Match": current.headers["ETag"]},
            json={"draft_version": current.json()["draft_version"], "document": document})
        self.assertEqual(saved.status_code, 200, saved.text)
        confirm = {"draft_version": saved.json()["draft_version"],
            "target_region": {"province_code": "310000", "city_code": "310100", "data_version": "test"},
            "source_completeness_acknowledged": True}
        rejected = self._client.post(f"/v1/exams/templates/{accepted['template_id']}/confirm",
            headers={"If-Match": saved.headers["ETag"]}, json=confirm)
        self.assertEqual(rejected.status_code, 422, rejected.text)
        document = saved.json()["document"]
        document["sections"][0]["score_x100"] = 100
        corrected = self._client.put(f"/v1/exams/template-documents/{accepted['template_id']}/draft",
            headers={"If-Match": saved.headers["ETag"]},
            json={"draft_version": saved.json()["draft_version"], "document": document})
        self.assertEqual(corrected.status_code, 200, corrected.text)
        confirm["draft_version"] = corrected.json()["draft_version"]
        accepted_confirmation = self._client.post(f"/v1/exams/templates/{accepted['template_id']}/confirm",
            headers={"If-Match": corrected.headers["ETag"]}, json=confirm)
        self.assertEqual(accepted_confirmation.status_code, 200, accepted_confirmation.text)

    def test_document_answer_and_undo_migrate_private_source_atomically(self):
        accepted = self._upload()
        with self._connect() as conn, conn.transaction():
            original = conn.execute("SELECT snapshot->'file_refs' FROM exam_template_versions WHERE template_id=%s AND template_version=1",
                (accepted["template_id"],)).fetchone()[0][0]
            original_id = original["asset_id"]
            bundle = {"schema_version": 1, "assets": [original], "errors": [], "complete": True,
                "manual_check_required": True, "pages": [{"asset_id": original_id, "page": 1,
                    "preview_asset_id": original_id, "width": 8, "height": 8,
                    "source_ids": ["s1", "s2", "s3"]}], "segments": [
                    {"source_id": sid, "asset_id": original_id, "page": 1, "paragraph_id": f"p{index}",
                     "bbox": None, "kind": "text", "asset_ref": None, "text": text}
                    for index, (sid, text) in enumerate((("s1", "题干"), ("s2", "答案：42"),
                                                         ("s3", "教师待核对答案")), 1)]}
            conn.execute("UPDATE exam_template_document_sources SET source_bundle=%s::jsonb WHERE template_id=%s",
                (json.dumps(bundle, ensure_ascii=False), accepted["template_id"]))
        self._run(accepted["parse_job_id"], FakeParser())
        template_id = accepted["template_id"]
        draft = self._client.get(f"/v1/exams/template-documents/{template_id}/draft")
        document = draft.json()["document"]
        private_response = self._client.get(
            f"/v1/exams/templates/{template_id}/answers?draft_version=2")
        self.assertEqual(private_response.status_code, 200, {
            "response": private_response.text,
            "job": self._client.get(f"/v1/exams/template-parse/jobs/{accepted['parse_job_id']}").json(),
            "draft_version": draft.json()["draft_version"]})
        initial_private = private_response.json()
        self.assertEqual([item["source_id"] for item in initial_private["unclassified"]], ["s3"],
            {"job": self._client.get(f"/v1/exams/template-parse/jobs/{accepted['parse_job_id']}").json(),
             "source_handling": document["source_handling"]})
        document["sections"][0]["questions"][0]["blocks"][0]["text"] = "教师编辑的原题正文"

        document["source_handling"][-1].update(disposition="document", node_id="q1")
        document["unresolved"] = [item for item in document["unresolved"] if "s3" not in item["source_ids"]]
        document["sections"][0]["questions"][0]["blocks"].append({
            "id": "teacher-s3", "type": "text", "origin": "source", "text": "教师待核对答案",
            "rows": None, "asset_id": None, "source_ids": ["s3"],
            "source_anchor": {"asset_id": document["assets"][0]["id"], "page": 1,
                "paragraph_id": "p3", "bbox": None}})
        saved = self._client.put(f"/v1/exams/template-documents/{template_id}/draft",
            headers={"If-Match": draft.headers["ETag"]},
            json={"draft_version": 2, "document": document})
        self.assertEqual(saved.status_code, 200, saved.text)
        private = self._client.get(f"/v1/exams/templates/{template_id}/answers?draft_version=3").json()
        self.assertNotIn("s3", [item["source_id"] for item in private["unclassified"]])

        current = self._client.get(f"/v1/exams/template-documents/{template_id}/draft")
        document = current.json()["document"]
        document["source_handling"][-1].update(disposition="unclassified", node_id=None)
        document["sections"][0]["questions"][0]["blocks"] = [
            block for block in document["sections"][0]["questions"][0]["blocks"]
            if "s3" not in block["source_ids"]]
        document["unresolved"].append({"id": "review-s3", "kind": "unclassified_source",
            "node_id": None, "field": None, "reason": "重新核对", "source_ids": ["s3"]})
        undone = self._client.put(f"/v1/exams/template-documents/{template_id}/draft",
            headers={"If-Match": current.headers["ETag"]},
            json={"draft_version": 3, "document": document})
        self.assertEqual(undone.status_code, 200, undone.text)
        restored = self._client.get(f"/v1/exams/templates/{template_id}/answers?draft_version=4").json()
        self.assertEqual(restored["unclassified"][0]["text"], "教师待核对答案")

        current = self._client.get(f"/v1/exams/template-documents/{template_id}/draft")
        document = current.json()["document"]
        document["source_handling"][-1].update(disposition="answer", node_id=None)
        document["unresolved"] = [item for item in document["unresolved"] if "s3" not in item["source_ids"]]
        answered = self._client.put(f"/v1/exams/template-documents/{template_id}/draft",
            headers={"If-Match": current.headers["ETag"]},
            json={"draft_version": 4, "document": document})
        self.assertEqual(answered.status_code, 200, answered.text)
        private = self._client.get(f"/v1/exams/templates/{template_id}/answers?draft_version=5").json()
        self.assertEqual(private["answers"][-1]["question_id"], "reference:s3")
        self.assertEqual(private["answers"][-1]["blocks"][0]["text"], "教师待核对答案")
