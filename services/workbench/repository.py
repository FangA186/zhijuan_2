"""PostgreSQL-backed sessions, messages, commands and files."""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import NAMESPACE_URL, uuid4, uuid5

from services.api.repositories import PostgresJobRepository
from .session_names import DISPLAY_NAME_SQL
from .undo_repository import WorkbenchUndoRepositoryMixin
from .upload_repository import WorkbenchUploadRepositoryMixin
from .message_admission import WorkbenchMessageAdmissionMixin


class WorkbenchConflict(RuntimeError): pass


class WorkbenchRepository(WorkbenchUndoRepositoryMixin, WorkbenchUploadRepositoryMixin, WorkbenchMessageAdmissionMixin):
    def __init__(self, jobs=None):
        self.jobs = jobs or PostgresJobRepository()
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg

    def _ensure_current(self):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('workbench:current',0))")
            row = conn.execute("SELECT session_id FROM workbench_sessions WHERE exam_id='current'").fetchone()
            if row: return row[0]
            session_id = str(uuid4())
            from .new_session import insert_session
            insert_session(conn, session_id, 'current', draft_first=True)
            return session_id

    def create(self, key, *, draft_first=False):
        session_id = str(uuid5(NAMESPACE_URL, "zhijuan-workbench:" + key))
        with self.psycopg.connect(self.dsn) as conn:
            from .new_session import insert_session
            insert_session(conn, session_id, session_id, draft_first=draft_first)
        return session_id

    def get(self, session_id):
        if session_id == "current": session_id = self._ensure_current()
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute(f"SELECT session_id,exam_id,{DISPLAY_NAME_SQL},version,updated_at,snapshot FROM workbench_sessions WHERE session_id=%s",
                               (session_id,)).fetchone()
            if not row: return None
            messages = conn.execute("SELECT message FROM workbench_messages WHERE session_id=%s ORDER BY created_at,message_id",
                                    (session_id,)).fetchall()
            files = conn.execute("SELECT file FROM workbench_files WHERE session_id=%s ORDER BY created_at,file_id",
                                 (session_id,)).fetchall()
        files = [copy.deepcopy(x[0]) for x in files]
        file_names = {item.get("id"): item.get("name") for item in files}
        messages = [copy.deepcopy(x[0]) for x in messages]
        for message in messages:
            if isinstance(message.get("attachments"), list):
                message["attachments"] = [
                    item if isinstance(item, dict) else {"asset_id": item, "name": file_names.get(item) or "附件"}
                    for item in message["attachments"]]
        return {"session_id": row[0], "exam_id": row[1], "title": row[2], "version": row[3],
                "updated_at": row[4].isoformat(), "state": copy.deepcopy(row[5]),
                "messages": messages, "files": files}

    def list(self):
        with self.psycopg.connect(self.dsn) as conn:
            rows = conn.execute(f"SELECT session_id,exam_id,{DISPLAY_NAME_SQL},version,updated_at FROM workbench_sessions ORDER BY updated_at DESC").fetchall()
        return [{"session_id": x[0], "exam_id": x[1], "title": x[2], "version": x[3], "updated_at": x[4].isoformat()} for x in rows]

    def rename_session(self, sid, version, name):
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute(f"SELECT version,{DISPLAY_NAME_SQL} FROM workbench_sessions "
                               "WHERE session_id=%s FOR UPDATE", (sid,)).fetchone()
            if row is None:
                return False
            if row[1] == name:
                return True
            if row[0] != version:
                raise WorkbenchConflict('会话已更新，请核对当前名称后再保存')
            conn.execute("UPDATE workbench_sessions SET snapshot=jsonb_set(snapshot,'{display_title}',"
                         "to_jsonb(%s::text)), version=version+1, updated_at=now() WHERE session_id=%s", (name, sid))
            return True

    def append_message(self, session_id, version, message_id, text, role):
        now = datetime.now(timezone.utc).isoformat()
        digest = hashlib.sha256(json.dumps([session_id, version, text, role], ensure_ascii=False).encode()).hexdigest()
        message = {"id": message_id, "role": "user", "text": text, "created_at": now,
                   "execution": {"status": "REJECTED", "summary": "尚无已实现的业务命令映射；内容未更改。", "version": version}}
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            prior = conn.execute("SELECT request_hash,message FROM workbench_messages WHERE message_id=%s", (message_id,)).fetchone()
            if prior:
                if prior[0] != digest: raise ValueError("Idempotency-Key 已用于不同消息")
                return prior[1]
            row = conn.execute("SELECT version FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            if not row: return None
            if row[0] != version: raise WorkbenchConflict("会话已更新，请重新读取后再发送")
            conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) VALUES (%s,%s,%s,%s,%s::jsonb)",
                         (message_id, session_id, version, digest, json.dumps(message, ensure_ascii=False)))
            conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES (%s,%s,%s,'REJECTED',%s::jsonb)",
                         (message_id, session_id, version, json.dumps(message["execution"], ensure_ascii=False)))
            conn.execute("UPDATE workbench_sessions SET version=version+1,updated_at=now() WHERE session_id=%s", (session_id,))
        return message

    def save_command_output(self, session_id, message_id, status, summary, *, invalidated=None, task=None, action=None, undo=None):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            message = conn.execute("SELECT message FROM workbench_messages WHERE message_id=%s AND session_id=%s FOR UPDATE",
                                   (message_id, session_id)).fetchone()
            if not row or not message: return False
            version = row[0] + 1
            user = dict(message[0]); user["execution"] = {"status": status, "summary": summary,
                "version": version, "invalidated": invalidated or []}
            if action: user["execution"].update(action)
            conn.execute("UPDATE workbench_messages SET message=%s::jsonb WHERE message_id=%s",
                         (json.dumps(user, ensure_ascii=False), message_id))
            reply_id = "assistant:" + message_id
            reply = {"id": reply_id, "role": "assistant", "text": summary,
                "created_at": datetime.now(timezone.utc).isoformat(), "execution": user["execution"]}
            conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) "
                "VALUES (%s,%s,%s,%s,%s::jsonb) ON CONFLICT(message_id) DO NOTHING",
                (reply_id, session_id, row[0], "", json.dumps(reply, ensure_ascii=False)))
            result = {**user["execution"], **({"undo": undo} if undo else {})}
            conn.execute("UPDATE workbench_commands SET status=%s,result=%s::jsonb WHERE command_id=%s",
                         (status, json.dumps(result, ensure_ascii=False), message_id))
            state = dict(row[1]); state["task"] = task
            conn.execute("UPDATE workbench_sessions SET version=%s,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                         (version, json.dumps(state), session_id))
            return True

    def reconciling_messages(self, limit=10):
        with self.psycopg.connect(self.dsn) as conn:
            rows = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='workbench_message' "
                "AND snapshot->>'status'='RECONCILING' AND COALESCE(snapshot->>'reconcile_auto_poll','true')='true' "
                "AND (snapshot->>'next_reconcile_at' IS NULL OR (snapshot->>'next_reconcile_at')::timestamptz<=now()) "
                "ORDER BY (snapshot->>'updated_at')::timestamptz LIMIT %s", (limit,)).fetchall()
        return [copy.deepcopy(row[0]) for row in rows]
