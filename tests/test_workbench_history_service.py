"""Isolated PostgreSQL fixture for history restore; no shared rows or model calls."""
from __future__ import annotations

import json
import os
import unittest
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch

import psycopg
from psycopg import sql

from tools.local_runtime import load_dotenv
from services.exam.history_service import HistoryService
from services.workbench.repository import WorkbenchRepository, WorkbenchConflict
from services.workbench.commands import apply_undo


class IsolatedPostgres:
    def __init__(self, dsn, schema): self.dsn, self.schema = dsn, schema
    def connect(self, _dsn=None):
        conn = psycopg.connect(self.dsn)
        conn.execute(sql.SQL("SET search_path TO {}").format(sql.Identifier(self.schema)))
        return conn


class WorkbenchHistoryTests(unittest.TestCase):
    def test_spec_undo_uses_revision_checked_business_service(self):
        session = {"version": 3, "exam_id": "current"}
        repository = SimpleNamespace(get=lambda _session_id: session)

        before = {"title": "before"}
        with patch("services.workbench.commands.store.get_spec_revision", return_value=8), \
             patch("services.workbench.commands.SpecService.get_spec", return_value={"title": "after"}), \
             patch("services.workbench.commands.SpecService.update_spec") as update:
            version = apply_undo(repository, "s1", 3,
                {"kind": "spec", "before": before, "after_revision": 8})
        self.assertEqual(version, 3)
        update.assert_called_once_with(before, expected_revision=8)

    def test_restore_copies_saved_questions_and_invalidates_all_old_checks(self):
        load_dotenv()
        dsn = os.environ["DATABASE_URL"]
        schema = "workbench_history_test_" + uuid4().hex
        with psycopg.connect(dsn) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        db = IsolatedPostgres(dsn, schema)
        try:
            with db.connect() as conn:
                conn.execute("CREATE TABLE generation_job_history(job_id text PRIMARY KEY, exam_id text, snapshot jsonb)")
                conn.execute("CREATE TABLE generation_jobs(exam_id text PRIMARY KEY, snapshot jsonb NOT NULL)")
                conn.execute("CREATE TABLE generation_job_results(job_id text,slot_id text,candidate jsonb,validation jsonb,revision int,PRIMARY KEY(job_id,slot_id))")
                conn.execute("CREATE TABLE generation_exam_state(exam_id text PRIMARY KEY,version int,state jsonb)")
                conn.execute("CREATE TABLE generation_exam_revisions(exam_id text PRIMARY KEY,spec_revision int)")
                slot = {"slot_id": "slot-1", "order": 1, "status": "READY", "score_x100": 10000}
                plan = {"revision": 1, "spec_revision": 1, "confirmed": True, "plan_hash": "hash-1", "slots": [slot]}
                old = {"job_id": "historic-job", "exam_id": "current", "status": "COMPLETED", "version": 4,
                    "updated_at": "2026-10-01T00:00:00+00:00", "spec_revision": 1, "revision": 1,
                    "total_slots": 1, "completed_slots": 1, "slots": [slot], "spec_snapshot": {"title": "历史卷"},
                    "plan_snapshot": plan, "usage_status": "reported"}
                current = {**old, "job_id": "prior-current", "spec_revision": 2, "spec_snapshot": {"title": "当前卷"}}
                state = {"spec": {"title": "当前卷"}, "spec_revision": 2, "blueprint": {"revision": 2},
                    "slots": [], "candidates": [], "validation": {"old": {"overall_status": "PASS"}},
                    "adjudications": {"old": {"status": "approved"}}}
                candidate = {"public": {"local_id": "q1"}, "private": {"answers": [{"value": "答案"}]}}
                conn.execute("INSERT INTO generation_job_history VALUES ('historic-job','current',%s::jsonb)", (json.dumps(old),))
                conn.execute("INSERT INTO generation_jobs VALUES ('current',%s::jsonb)", (json.dumps(current),))
                conn.execute("INSERT INTO generation_job_results VALUES ('historic-job','slot-1',%s::jsonb,%s::jsonb,1)",
                    (json.dumps(candidate), json.dumps({"overall_status": "PASS"})))
                conn.execute("INSERT INTO generation_exam_state VALUES ('current',3,%s::jsonb)", (json.dumps(state),))
                conn.execute("INSERT INTO generation_exam_revisions VALUES ('current',2)")
            repo = SimpleNamespace(psycopg=db, dsn="isolated")
            with patch("services.exam.history_service.validate_spec"):
                first = HistoryService.restore("historic-job", repo, "message-1")
                replay = HistoryService.restore("historic-job", repo, "message-1")
            self.assertEqual(first["job_id"], replay["job_id"])
            self.assertIn(first["job_id"], {item["job_id"] for item in HistoryService.search(repository=repo)})
            with db.connect() as conn:
                job = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id='current'").fetchone()[0]
                result = conn.execute("SELECT candidate,validation FROM generation_job_results WHERE job_id=%s", (job["job_id"],)).fetchone()
                restored = conn.execute("SELECT state FROM generation_exam_state WHERE exam_id='current'").fetchone()[0]
            self.assertEqual(result[0]["private"]["answers"][0]["value"], "答案")
            self.assertEqual(result[1]["overall_status"], "REVIEW")
            self.assertEqual(restored["spec"]["title"], "历史卷")
            self.assertEqual(restored["adjudications"], {})
        finally:
            with psycopg.connect(dsn) as conn:
                conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))

    def test_undo_log_is_versioned_idempotent_and_never_in_message_projection(self):
        load_dotenv()
        dsn, schema = os.environ["DATABASE_URL"], "workbench_undo_test_" + uuid4().hex
        with psycopg.connect(dsn) as conn:
            conn.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
        db = IsolatedPostgres(dsn, schema)
        try:
            with db.connect() as conn:
                conn.execute("CREATE TABLE workbench_sessions(session_id text PRIMARY KEY,exam_id text,title text,version int,updated_at timestamptz,snapshot jsonb)")
                conn.execute("CREATE TABLE workbench_messages(message_id text PRIMARY KEY,session_id text,target_version int,request_hash text,message jsonb,created_at timestamptz DEFAULT now())")
                conn.execute("CREATE TABLE workbench_commands(command_id text PRIMARY KEY,session_id text,target_version int,status text,result jsonb,created_at timestamptz DEFAULT now())")
                conn.execute("CREATE TABLE workbench_files(file_id text,session_id text,kind text,version int,file jsonb,created_at timestamptz DEFAULT now())")
                conn.execute("INSERT INTO workbench_sessions VALUES ('s1','s1','卷',3,now(),'{}'::jsonb)")
                conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES ('c1','s1',2,'APPLIED',%s::jsonb)",
                    (json.dumps({"undo": {"kind": "spec", "before": {"title": "旧卷"}}}),))
            repo = WorkbenchRepository(SimpleNamespace(psycopg=db, dsn="isolated"))
            self.assertEqual(repo.undoable("s1")["command_id"], "c1")
            self.assertTrue(repo.finish_undo("s1", "c1", 3, "u1", "assistant:undo:u1"))
            replay = repo.undo_replay("s1", "c1", 3, "u1")
            self.assertEqual(replay["version"], 4)
            self.assertTrue(all("undo" not in message for message in replay["messages"]))
            with db.connect() as conn:
                conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES ('c2','s1',3,'APPLIED',%s::jsonb)",
                    (json.dumps({"undo": {"kind": "spec", "before": {"title": "另一卷"}}}),))
            with self.assertRaises(WorkbenchConflict): repo.finish_undo("s1", "c2", 3, "u2", "assistant:undo:u2")
        finally:
            with psycopg.connect(dsn) as conn:
                conn.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))


if __name__ == "__main__": unittest.main()
