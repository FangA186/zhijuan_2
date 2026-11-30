"""Persist and consume one undo action without exposing private snapshots."""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone


class WorkbenchUndoRepositoryMixin:
    def undo_replay(self, session_id, command_id, expected_version, undo_key):
        digest = hashlib.sha256(f"undo:{session_id}:{command_id}:{expected_version}".encode()).hexdigest()
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT result FROM workbench_commands WHERE command_id=%s AND session_id=%s",
                               (undo_key, session_id)).fetchone()
        if not row: return None
        result = row[0]
        if result.get("undo_of") != command_id or result.get("request_hash") != digest:
            raise ValueError("撤销幂等键已用于其他请求")
        return self.get(session_id)

    def undoable(self, session_id):
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT command_id,result FROM workbench_commands WHERE session_id=%s AND status='APPLIED' "
                "AND result ? 'undo' AND NOT COALESCE((result->>'undone')::boolean,false) "
                "ORDER BY created_at DESC LIMIT 1", (session_id,)).fetchone()
        return {"command_id": row[0], **copy.deepcopy(row[1]["undo"])} if row else None

    def finish_undo(self, session_id, command_id, expected_version, undo_key, message_id, source_message_id=None):
        from .repository import WorkbenchConflict
        now = datetime.now(timezone.utc).isoformat()
        digest = hashlib.sha256(f"undo:{session_id}:{command_id}:{expected_version}".encode()).hexdigest()
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            prior = conn.execute("SELECT result FROM workbench_commands WHERE command_id=%s", (undo_key,)).fetchone()
            if prior:
                if prior[0].get("undo_of") != command_id or prior[0].get("request_hash") != digest:
                    raise ValueError("撤销幂等键已用于其他请求")
                return True
            row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            target = conn.execute("SELECT result FROM workbench_commands WHERE command_id=%s AND session_id=%s FOR UPDATE",
                                  (command_id, session_id)).fetchone()
            if not row or not target: return None
            if row[0] != expected_version: raise WorkbenchConflict("会话版本已变化，未撤销")
            from .workflow_policy import workflow_busy
            if workflow_busy(row[1]): raise WorkbenchConflict("当前会话整卷流程仍在执行或待核对，暂不能撤销")
            if (row[1].get("task") or {}).get("status") in {"QUEUED", "RUNNING", "RECONCILING"}:
                raise WorkbenchConflict("当前任务仍在执行或待对账，暂不能撤销")
            result = dict(target[0]);
            if not result.get("undo") or result.get("undone"): raise WorkbenchConflict("该命令已撤销或不可撤销")
            result["undone"] = True
            conn.execute("UPDATE workbench_commands SET result=%s::jsonb WHERE command_id=%s",
                         (json.dumps(result, ensure_ascii=False), command_id))
            message = {"id": message_id, "role": "assistant", "text": "已通过对应业务服务撤销最近一次修改。",
                "created_at": now, "execution": {"status": "APPLIED", "summary": "已撤销并保存新版本。", "version": row[0] + 1}}
            conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) VALUES (%s,%s,%s,%s,%s::jsonb)",
                (message_id, session_id, row[0], "", json.dumps(message, ensure_ascii=False)))
            if source_message_id:
                user = conn.execute("SELECT message FROM workbench_messages WHERE message_id=%s AND session_id=%s FOR UPDATE",
                                    (source_message_id, session_id)).fetchone()
                if user:
                    execution = {"status": "APPLIED", "summary": "已撤销并保存新版本。", "version": row[0] + 1}
                    conn.execute("UPDATE workbench_messages SET message=%s::jsonb WHERE message_id=%s",
                        (json.dumps({**user[0], "execution": execution}, ensure_ascii=False), source_message_id))
                    conn.execute("UPDATE workbench_commands SET status='APPLIED',result=%s::jsonb WHERE command_id=%s",
                        (json.dumps(execution, ensure_ascii=False), source_message_id))
            conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES (%s,%s,%s,'APPLIED',%s::jsonb)",
                (undo_key, session_id, row[0], json.dumps({"undo_of": command_id, "request_hash": digest})))
            state = dict(row[1]); state["task"] = None
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                (json.dumps(state), session_id))
            return True
