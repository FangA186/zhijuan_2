"""Upload admission and terminal messages use fake persistence only."""
import hashlib
import json
import unittest
from contextlib import nullcontext
from unittest.mock import Mock, patch

from services.api.routes import workbench_routes
from services.workbench.repository import WorkbenchRepository
from services.workbench.commands import _need_explicit
from services.workbench.template_upload_link import link_workbench_upload, lock_workbench_upload
from services.workbench.uploads import upload_structure


class Cursor:
    def __init__(self, row=None): self.row = row
    def fetchone(self): return self.row
    def fetchall(self): return self.row or []


class Connection:
    def __init__(self, rows=()): self.rows, self.calls = list(rows), []
    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        reads = any(table in sql for table in ("FROM workbench_sessions", "FROM workbench_messages", "FROM generation_jobs"))
        return Cursor(self.rows.pop(0) if reads and self.rows else None)
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def transaction(self): return nullcontext()


class UnifiedUploadTests(unittest.TestCase):
    def setUp(self):
        guard = patch("psycopg.connect", side_effect=AssertionError("real database access forbidden"))
        guard.start(); self.addCleanup(guard.stop)

    def test_hash_binds_text_and_empty_text_keeps_old_identity(self):
        prepared = [{"filename": "ref.pdf", "bytes": b"pdf", "media_type": "application/pdf"}]
        store = Mock(); store.save.return_value = {"asset_id": "a1", "filename": "ref.pdf", "media_type": "application/pdf", "storage_key":"test/ref.pdf", "sha256":__import__("hashlib").sha256(b"pdf").hexdigest()}
        document_repo = Mock(create_upload=Mock(side_effect=lambda snapshot, draft, job: job))
        jobs = Mock(find_request_key=Mock(return_value=None))
        parse_class = Mock(return_value=jobs)
        parse_class.new_job = Mock(side_effect=lambda *args, **kwargs: {"job_id": "j1", "request_hash": args[2], **kwargs})
        patches = [patch("services.workbench.uploads.validate_files", return_value=prepared),
            patch("services.workbench.uploads.TemplateFileStore", return_value=store),
            patch("services.workbench.uploads.ParseJobRepository", parse_class),
            patch("services.workbench.uploads.TemplateDocumentRepository", return_value=document_repo),
            patch("services.workbench.uploads.TemplateDocumentService._empty_document", return_value={})]
        with patches[0], patches[1], patches[2], patches[3], patches[4]:
            empty = upload_structure("s1", 3, [("ref.pdf", b"pdf")], "key-empty", "")
            text = upload_structure("s1", 3, [("ref.pdf", b"pdf")], "key-text", "保留作文题")
        old_shape = {"session_id": "s1", "version": 3, "files": [("ref.pdf", hashlib.sha256(b"pdf").hexdigest())]}
        self.assertEqual(empty["request_hash"], hashlib.sha256(json.dumps(old_shape, sort_keys=True, ensure_ascii=False).encode()).hexdigest())
        self.assertNotEqual(text["request_hash"], empty["request_hash"])
        self.assertEqual((text["workbench_text"], text["workbench_message_id"]), ("保留作文题", "upload:key-text"))

    def test_route_accepts_optional_text_and_admits_one_upload(self):
        body = workbench_routes.UploadRequest(target_version=2,
            files=[workbench_routes.UploadFile(filename="ref.pdf", content_base64="cGRm")], text=" 按课文范围 ")
        with patch.object(workbench_routes, "upload_structure") as upload, \
             patch.object(workbench_routes, "require_background"), \
             patch.object(workbench_routes, "_snapshot", return_value={"session_id": "s1"}):
            self.assertEqual(workbench_routes.upload_files("s1", body, "key"), {"session_id": "s1"})
        upload.assert_called_once_with("s1", 2, [("ref.pdf", b"pdf")], "key", "按课文范围")
        self.assertEqual(workbench_routes.UploadRequest(target_version=2, files=body.files).text, "")
        with self.assertRaises(ValueError):
            workbench_routes.UploadRequest(target_version=2, files=body.files, text="x" * 8001)

    def test_upload_message_is_atomic_and_uses_real_status_when_snapshot_is_stale(self):
        conn = Connection([(4, {"task": {"id": "old", "status": "QUEUED"}}), ({"status": "COMPLETED"},)])
        job = {"workbench_session_id": "s1", "workbench_target_version": 4, "workbench_message_id": "upload:k",
            "workbench_text": "保留作文题", "request_hash": "digest", "job_id": "new", "created_at": "now"}
        session = lock_workbench_upload(conn, job)
        link_workbench_upload(conn, session, {"template_id": "t1", "file_refs": [{"asset_id": "a1",
            "filename": "ref.pdf", "media_type": "application/pdf"}]}, job)
        params = next(args for sql, args in conn.calls if "INSERT INTO workbench_messages" in sql)
        message = json.loads(params[-1])
        self.assertEqual((message["text"], message["attachments"], params[:4]),
            ("保留作文题", [{"asset_id": "a1", "name": "ref.pdf"}], ("upload:k", "s1", 4, "digest")))

    def test_upload_is_blocked_during_workflow_even_if_planner_is_terminal(self):
        from services.template_documents.repository import DraftConflict
        conn = Connection([(4, {"workflow": {"stage": "generating"}, "task": {"id": "old"}}),
                           ({"status": "COMPLETED"},)])
        job = {"workbench_session_id": "s1", "workbench_target_version": 4}
        with self.assertRaisesRegex(DraftConflict, "整卷流程仍在执行"):
            lock_workbench_upload(conn, job)

    def test_legacy_attachment_ids_are_projected_from_session_files_without_writes(self):
        class ReadConnection:
            def __enter__(self): return self
            def __exit__(self, *_): return False
            def execute(self, sql, params=()):
                if "FROM workbench_sessions" in sql:
                    from datetime import datetime, timezone
                    return Cursor(("s1", "s1", "Test", 2, datetime.now(timezone.utc), {}))
                if "FROM workbench_messages" in sql:
                    return Cursor([({"id": "m1", "role": "user", "text": "", "attachments": ["a1"]},)])
                return Cursor([({"id": "a1", "name": "ref.pdf"},)])
        jobs = Mock(dsn="fake", psycopg=Mock(connect=Mock(return_value=ReadConnection())))
        session = WorkbenchRepository(jobs).get("s1")
        self.assertEqual(session["messages"][0]["attachments"], [{"asset_id": "a1", "name": "ref.pdf"}])

    def test_parse_success_and_failure_publish_real_terminal_messages(self):
        original = {"id": "upload:k", "role": "user", "text": "按课文范围"}
        success = Connection([(5, {"task": {"id": "j1"}}, "current"), (original,)])
        jobs = Mock(dsn="fake", psycopg=Mock(connect=Mock(return_value=success)))
        repo = WorkbenchRepository(jobs)
        artifacts = [{"template_id": "t1", "asset": {"asset_id": "a2", "filename": "blank.pdf", "media_type": "application/pdf"}}]
        self.assertTrue(repo.save_structure("s1", 5, {"version": 1, "template_id": "t1"}, artifacts, "upload:k"))
        success_messages = [json.loads(args[-1]) for sql, args in success.calls if "INSERT INTO workbench_messages" in sql]
        self.assertEqual(success_messages[0]["execution"]["status"], "APPLIED")
        self.assertIn("模板结构已更新", success_messages[0]["text"])
        failure = Connection([(8, {"task": {"id": "j2"}}, "current"), (original,)])
        jobs.psycopg.connect.return_value = failure
        repo.fail_task("s1", "FAILED", "parse error", "upload:k")
        failed_messages = [json.loads(args[-1]) for sql, args in failure.calls if "INSERT INTO workbench_messages" in sql]
        self.assertEqual(failed_messages[0]["execution"]["status"], "FAILED")
        self.assertIn("解析失败", failed_messages[0]["text"])

    def test_undo_is_available_only_for_an_explicit_positive_text_command(self):
        self.assertTrue(_need_explicit("undo", "撤销上一步修改"))
        self.assertFalse(_need_explicit("undo", "不要撤销上一步"))


if __name__ == "__main__": unittest.main()
