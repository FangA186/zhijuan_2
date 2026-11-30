import hashlib
import json
import unittest
from unittest.mock import Mock, patch

from fastapi import HTTPException

from services.api.routes import workbench_routes
from services.workbench.repository import WorkbenchConflict, WorkbenchRepository


class FakeCursor:
    def __init__(self, row=None):
        self.row = row

    def fetchone(self):
        return self.row


class FakeConnection:
    def __init__(self, prior=None, task_job=None, workflow_stage=None):
        self.prior = prior
        self.task_job = task_job
        self.workflow_stage = workflow_stage
        self.sql = []

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def transaction(self):
        from contextlib import nullcontext
        return nullcontext()

    def execute(self, sql, params=()):
        self.sql.append(sql)
        if "SELECT request_hash FROM workbench_messages" in sql:
            return FakeCursor(self.prior)
        if "SELECT version,snapshot FROM workbench_sessions" in sql:
            state = {"task": {"id": "old-job", "status": "QUEUED"}}
            if self.workflow_stage: state["workflow"] = {"stage": self.workflow_stage}
            return FakeCursor((7, state))
        if "SELECT snapshot FROM generation_jobs" in sql:
            return FakeCursor(self.task_job)
        return FakeCursor()


class FakePsycopg:
    def __init__(self, connection):
        self.connection = connection

    def connect(self, dsn):
        return self.connection


class WorkbenchMessageAdmissionTests(unittest.TestCase):
    def setUp(self):
        guard = patch("psycopg.connect", side_effect=AssertionError("real database access is forbidden in this test"))
        guard.start()
        self.addCleanup(guard.stop)

    def repository(self, connection):
        jobs = Mock(dsn="fake-only", psycopg=FakePsycopg(connection))
        return WorkbenchRepository(jobs=jobs)

    def test_failed_snapshot_task_is_not_treated_as_active_and_hash_uses_messages(self):
        connection = FakeConnection(task_job=({"status": "FAILED"},))
        repo = self.repository(connection)
        repo.get = Mock(return_value={"version": 8})

        self.assertEqual(repo.admit_message("session", 7, "message", "hello", "teacher"), {"version": 8})
        sql = "\n".join(connection.sql)
        self.assertIn("SELECT request_hash FROM workbench_messages", sql)
        self.assertNotIn("request_hash FROM workbench_commands", sql)
        self.assertIn("snapshot->>'job_id'=%s FOR UPDATE", sql)
        self.assertIn("INSERT INTO generation_job_outbox", sql)

    def test_message_replay_checks_persisted_hash_without_writing(self):
        digest = hashlib.sha256(json.dumps(
            ["session", 7, "hello", "teacher"], ensure_ascii=False
        ).encode()).hexdigest()
        connection = FakeConnection(prior=(digest,))
        repo = self.repository(connection)
        repo.get = Mock(return_value={"version": 8})

        self.assertEqual(repo.admit_message("session", 7, "message", "hello", "teacher"), {"version": 8})
        self.assertEqual(len(connection.sql), 2)
        with self.assertRaises(ValueError):
            repo.admit_message("session", 7, "message", "changed", "teacher")
        self.assertEqual(len(connection.sql), 4)

    def test_completed_planner_job_does_not_open_gap_for_new_message(self):
        connection = FakeConnection(task_job=({"status": "COMPLETED"},), workflow_stage="planning")
        repo = self.repository(connection)
        with self.assertRaisesRegex(WorkbenchConflict, "整卷流程仍在执行"):
            repo.admit_message("session", 7, "message", "改规格", "teacher")
        self.assertFalse(any("INSERT INTO generation_jobs" in sql for sql in connection.sql))

    def test_send_message_route_handles_result_and_missing_session(self):
        body = workbench_routes.MessageRequest(message_id="message", target_version=7,
                                               text="hello", role="teacher")
        with patch.object(workbench_routes, "WorkbenchRepository") as repo, \
             patch.object(workbench_routes, "require_background"), \
             patch.object(workbench_routes, "_snapshot", return_value={"session_id": "session"}):
            repo.return_value.admit_message.return_value = {"version": 8}
            self.assertEqual(workbench_routes.send_message("session", body, "message"),
                             {"session_id": "session"})
            repo.return_value.admit_message.return_value = None
            with self.assertRaises(HTTPException) as error:
                workbench_routes.send_message("session", body, "message")
        self.assertEqual(error.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()
