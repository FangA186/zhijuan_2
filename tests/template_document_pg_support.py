"""Synthetic parser fixtures for the opt-in PostgreSQL acceptance."""
import io
import base64
import json
import threading
import zipfile
from unittest.mock import patch

from reference_code.adapter_contract import RunResult
from services.hermes_adapter.schema_validator import validate_template_parse_mapping

TARGET_DB = "zhijuan_template_editor_20261009_test"


class FakeParser:
    def __init__(self, release=None, started=None, fail=False, malformed=False):
        self.release, self.started, self.fail, self.malformed = release, started, fail, malformed

    def require_isolated_profile(self):
        return None

    def parse_chunk(self, job, index, segments, emit, cancelled):
        if self.started:
            self.started.set()
        if self.release and not self.release.wait(20):
            return RunResult("TIMED_OUT", None, (), {}, "FAKE_WAIT_TIMEOUT")
        if self.fail:
            return RunResult("FAILED", None, (), {}, "FAKE_PARSE_FAILURE")
        emit({"event": "hermes_run_admitted", "run_id": f"run_test_{job['job_id']}_{index}"})
        emit({"event": "hermes_run_completed", "usage": {"input_tokens": 10, "output_tokens": 10}})
        ids = [item["source_id"] for item in segments]
        payload = {"schema_version": 1, "template_id": job["template_id"],
            "document_title": "集成试卷", "duration_minutes": 30, "total_score_x100": 100,
            "nodes": [{"id": "sec1", "kind": "section", "parent_id": None, "order": 0,
                "title": "一、阅读", "label": "", "question_kind": None, "score_x100": 100,
                "material_ids": [], "source_ids": [], "math_source_ids": []},
                {"id": "q1", "kind": "question", "parent_id": "sec1", "order": 0,
                "title": "", "label": "1", "question_kind": "short_answer", "score_x100": 100,
                "material_ids": [], "source_ids": ids[:1], "math_source_ids": []}],
            "document_source_ids": [], "answer_sources": ([{"question_id": "q1",
                "source_ids": ids[1:2], "math_source_ids": []}] if len(ids) > 1 else []),
            "unclassified_source_ids": ids[2:]}
        if self.malformed:
            payload["private_debug"] = "答案：42"
        if not self.malformed:
            validate_template_parse_mapping(payload)
        return RunResult("SUCCEEDED", payload, (),
            {"input_tokens": 10, "output_tokens": 10}, None)


def cleanup_test_state(cls):
    if hasattr(cls, "_client"):
        cls._client.close()
    if getattr(cls, "_templates", None):
        with cls._connect() as conn, conn.transaction():
            ids = cls._templates
            jobs = [row[0] for row in conn.execute(
                "SELECT snapshot->>'job_id' FROM generation_jobs WHERE snapshot->>'template_id'=ANY(%s)",
                (ids,)).fetchall()]
            conn.execute("DELETE FROM generation_job_outbox WHERE job_id=ANY(%s)", (jobs,))
            conn.execute("DELETE FROM generation_jobs WHERE snapshot->>'template_id'=ANY(%s)", (ids,))
            conn.execute("DELETE FROM exam_template_current_selection WHERE snapshot->>'template_id'=ANY(%s)",
                         (ids,))
            for table in ("exam_template_confirmations", "exam_template_private_answers",
                          "exam_template_document_drafts", "exam_template_document_sources",
                          "exam_template_versions", "exam_templates"):
                conn.execute(f"DELETE FROM {table} WHERE template_id=ANY(%s)", (ids,))
            conn.execute("DELETE FROM exam_template_current_selection WHERE selection_key='current'")
            conn.execute("DELETE FROM generation_jobs WHERE exam_id='current'")
            if cls._baseline_current_selection:
                key, confirmation, snapshot = cls._baseline_current_selection
                conn.execute("INSERT INTO exam_template_current_selection(selection_key,confirmation_id,snapshot) VALUES (%s,%s,%s::jsonb)",
                    (key, confirmation, json.dumps(snapshot)))
            if cls._baseline_current_job:
                conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES ('current',%s::jsonb)",
                             (json.dumps(cls._baseline_current_job[0]),))
    for patcher in getattr(cls, "_patchers", []):
        patcher.stop()
    for name in ("_bundle_patch", "_connect_patch", "_store_patch"):
        patcher = getattr(cls, name, None)
        if patcher:
            patcher.stop()
    if hasattr(cls, "_temp"):
        cls._temp.cleanup()


def upload_and_assert_admission(cls, filename, content):
    key = f"pg-test-{threading.get_ident()}-{len(cls._templates)}"
    response = cls._client.post("/v1/exams/templates/upload", headers={"Idempotency-Key": key}, json={
        "files": [{"filename": filename, "content_base64": base64.b64encode(content).decode()}],
        "target_region": {"province_code": "310000", "city_code": "310100", "data_version": "test"},
        "curriculum": {"textbook_id": "test", "subject": "test", "grade": "test", "volume": "test"},
        "purpose": "test"})
    assert response.status_code == 202, response.text
    accepted = response.json()
    cls._templates.append(accepted["template_id"])
    latest = cls._client.get(f"/v1/exams/templates/{accepted['template_id']}/template-parse/jobs/latest")
    assert latest.status_code == 200 and latest.json()["job_id"] == accepted["parse_job_id"]
    assert not ({"source", "source_bundle", "proposal", "answers"} & latest.json().keys())
    with cls._connect() as conn:
        job = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s",
                           (accepted["parse_job_id"],)).fetchone()[0]
        assert job["status"] == "QUEUED" and job["max_calls"] == 32 and job["planned_calls"] is None
        outbox = conn.execute("SELECT count(*) FROM generation_job_outbox WHERE job_id=%s",
                              (accepted["parse_job_id"],)).fetchone()[0]
        assert outbox == 1
        bundle = conn.execute("SELECT source_bundle FROM exam_template_document_sources WHERE template_id=%s",
                              (accepted["template_id"],)).fetchone()[0]
        assert bundle is None
    return accepted


def synthetic_docx():
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w") as archive:
        archive.writestr("word/document.xml", '<w:document xmlns:w="urn:word"><w:body/></w:document>')
    return output.getvalue()


def prepared_bundle(prepared, template_id, file_store, png):
    original = prepared[0]["original_ref"]
    assets, page_asset, preview = [original], original, original
    if original["media_type"].endswith("wordprocessingml.document"):
        from pypdf import PdfWriter
        pdf = PdfWriter(); pdf.add_blank_page(width=100, height=100)
        data = io.BytesIO(); pdf.write(data)
        page_asset = {**file_store.save(template_id, "preview.pdf", data.getvalue()),
                      "role": "document_pdf", "source_asset_id": original["asset_id"]}
        preview = {**file_store.save(template_id, "page.png", png), "role": "page_preview"}
        assets += [page_asset, preview]
    return {"schema_version": 1, "assets": assets, "errors": [], "complete": True,
        "manual_check_required": True,
        "pages": [{"asset_id": page_asset["asset_id"], "page": 1,
                   "preview_asset_id": preview["asset_id"], "width": 8, "height": 8}],
        "segments": [
            {"source_id": "s1", "asset_id": page_asset["asset_id"], "page": 1,
             "paragraph_id": "p1", "bbox": None, "text": "集成试卷 一、阅读 第1题：题干", "kind": "text", "asset_ref": None},
            {"source_id": "s2", "asset_id": page_asset["asset_id"], "page": 1,
             "paragraph_id": "p2", "bbox": None, "text": "答案：42", "kind": "text", "asset_ref": None}]}


def assert_docx_asset_routes(client, template_id, draft, docx, png):
    details = draft["asset_details"]
    original = next(key for key, value in details.items() if value["role"] == "original")
    derived = next(key for key, value in details.items() if value["role"] == "document_pdf")
    page_url = details[original]["page_urls"][0]["url"]
    assert details[derived]["source_asset_id"] == original
    assert page_url == f"/v1/exams/templates/{template_id}/assets/{derived}/pages/1"
    assert client.get(f"/v1/exams/templates/{template_id}/assets/{original}").content == docx
    pdf = client.get(f"/v1/exams/templates/{template_id}/assets/{derived}")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF-")
    with patch("services.api.routes.template_search_routes.render_pdf_page", return_value=png):
        page = client.get(page_url)
    assert page.status_code == 200 and page.content == png


def confirm_template(client, template_id, version):
    response = client.post(f"/v1/exams/templates/{template_id}/confirm",
        headers={"If-Match": f'"{version}"'}, json={"draft_version": version,
            "target_region": {"province_code": "310000", "city_code": "310100", "data_version": "test"},
            "source_completeness_acknowledged": True})
    assert response.status_code == 200, response.text
    return response.json()


def set_current_plan(cls, job_id):
    plan = {"job_id": job_id, "status": "RUNNING", "version": 1, "stop_requested": False}
    with cls._connect() as conn, conn.transaction():
        conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES ('current',%s::jsonb) "
                     "ON CONFLICT(exam_id) DO UPDATE SET snapshot=EXCLUDED.snapshot",
                     (json.dumps(plan),))


def assert_current_plan_invalidated(cls):
    with cls._connect() as conn:
        assert conn.execute("SELECT count(*) FROM exam_template_current_selection WHERE selection_key='current'").fetchone()[0] == 0
        plan = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id='current'").fetchone()[0]
        assert plan["status"] == "RECONCILING" and plan["stop_requested"] is True
