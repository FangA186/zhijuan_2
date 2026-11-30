"""Persist parse artifacts and user-visible upload completion in the same transaction."""
from __future__ import annotations

import json
from datetime import datetime, timezone

WORKBENCH_FILE_KINDS = frozenset({"original", "blank", "generated"})


def _persistable_file_kind(value):
    if value == "layout_preview": return None
    if value not in WORKBENCH_FILE_KINDS: raise ValueError("工作台文件类型不受数据库约束支持")
    return value


class WorkbenchUploadRepositoryMixin:
    def save_workflow(self, session_id, expected_version, workflow, *, task=None,
                      assistant_message=None, files=()):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE",
                               (session_id,)).fetchone()
            if not row: return None
            if row[0] != expected_version:
                from .repository import WorkbenchConflict
                raise WorkbenchConflict("工作会话版本已变化，工作流修改未保存")
            state = dict(row[1])
            if workflow.get("title_command") != (state.get("workflow") or {}).get("title_command") and workflow.get("title_command"):
                from .session_names import apply_paper_name
                apply_paper_name(state, (workflow.get("draft") or {}).get("title"))
            state["workflow"] = workflow
            if task is not None: state["task"] = task
            for file in files:
                existing = conn.execute("SELECT session_id,file FROM workbench_files WHERE file_id=%s FOR UPDATE",
                    (file["id"],)).fetchone()
                if existing:
                    if existing[0] != session_id or existing[1].get("job_id") != file.get("job_id"):
                        raise ValueError("生成文件ID已绑定到其他工作会话")
                    if (existing[1].get('audience') != file.get('audience') or existing[1].get('media_type') != file.get('media_type')):
                        raise ValueError('生成文件身份已变化')
                    conn.execute('UPDATE workbench_files SET version=%s,file=%s::jsonb WHERE file_id=%s',
                        (file['version'],json.dumps(file,ensure_ascii=False),file['id']))
                    continue
                conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,version,file) "
                    "VALUES (%s,%s,'generated',%s,%s::jsonb)",
                    (file["id"], session_id, file["version"], json.dumps(file, ensure_ascii=False)))
            if assistant_message:
                message_id = assistant_message["id"]
                conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) "
                    "VALUES (%s,%s,%s,'',%s::jsonb) ON CONFLICT(message_id) DO NOTHING",
                    (message_id, session_id, row[0], json.dumps(assistant_message, ensure_ascii=False)))
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                         (json.dumps(state, ensure_ascii=False), session_id))
            return expected_version + 1

    @staticmethod
    def read_sources_after_parse(session_id):
        """Best-effort: the teacher asked for everything to be read once the parse lands."""
        try:
            from .scope_hint import start_full_scope
            start_full_scope(session_id)
        except Exception:
            pass

    def pending_generation_workflows(self, limit=20):
        with self.psycopg.connect(self.dsn) as conn:
            rows = conn.execute("SELECT session_id FROM workbench_sessions WHERE snapshot->'workflow'->>'stage' "
                "IN ('planning','generating','rendering','reconciling') ORDER BY updated_at LIMIT %s", (limit,)).fetchall()
        return [row[0] for row in rows]

    def get_file_registration(self, file_id):
        """Return the exact file registration; callers must validate its template and kind."""
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT file FROM workbench_files WHERE file_id=%s", (file_id,)).fetchone()
        return row[0] if row else None

    def save_structure(self, session_id, expected_version, structure, artifacts, message_id=None, *, expected_spec_revision=None, render_fit_report=None, native_template=None, binding_stage=None):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            row = conn.execute("SELECT version,snapshot,exam_id FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            if not row: return False
            if row[0] != expected_version:
                from .repository import WorkbenchConflict
                raise WorkbenchConflict("解析期间会话已变化，结构未覆盖新内容")
            state = dict(row[1]); state["structure"] = structure
            state['structure_binding_stage'] = {**(binding_stage or {'status': 'PENDING'}),
                'template_id': structure['template_id'], 'structure_version': structure['version']}
            state.pop("native_template", None)
            if native_template is not None: state["native_template"] = native_template
            reference_layout = dict(state.get("reference_layout") or {})
            if reference_layout.get("status") == "LOCKED":
                reference_layout["status"] = "STALE"
                reference_layout["invalidated_reason"] = "试卷结构版本已变化，题区绑定需要重新确认。"
                state["reference_layout"] = reference_layout
            from .structure_evidence import invalidate_structure_evidence
            workflow = invalidate_structure_evidence(state.get("workflow"))
            for key in ("confirmed_template", "authorization", "plan_id", "generation_job_id"):
                workflow.pop(key, None)
            workflow.update(stage="specification", summary="模板结构已更新，请在对话中重新核对并确认。")
            if render_fit_report is not None:
                workflow["render_fit_report"] = render_fit_report
                workflow["summary"] = ("模板结构已提取；参考版式预览待核对，尚未锁版。" if render_fit_report.get("status") == "PREVIEW"
                    else "模板结构已提取；当前版式几何不完整，未生成保真文件。")
            state["workflow"] = workflow
            state["task"] = {**state.get("task", {}), "status": "COMPLETED", "stage": "done", "progress": 100}
            for item in artifacts:
                asset, template_id = item["asset"], item["template_id"]
                url = f"/v1/exams/templates/{template_id}/assets/{asset['asset_id']}"
                kind = _persistable_file_kind(item.get("kind", "blank"))
                if kind is None: continue
                file = {"id": asset["asset_id"], "kind": kind, "name": asset["filename"],
                    "version": structure["version"], "status": "READY", "media_type": asset["media_type"],
                    "template_id": template_id, "download_url": url,
                    "preview_url": url if asset["media_type"] == "application/pdf" else None}
                conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,version,file) VALUES (%s,%s,%s,%s,%s::jsonb)",
                    (asset["asset_id"], session_id, kind, structure["version"], json.dumps(file, ensure_ascii=False)))
            if row[2] != "current":
                scoped = conn.execute("SELECT version,state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE",
                    (row[2],)).fetchone()
                if expected_spec_revision is not None and (scoped[1] if scoped else {}).get('spec_revision', 0) != expected_spec_revision:
                    from .repository import WorkbenchConflict
                    raise WorkbenchConflict('补齐期间试卷规格已变化，结构未覆盖新配置')
                if scoped:
                    exam_state = dict(scoped[1]); exam_state["template_selection"] = None
                    blueprint = dict(exam_state.get("blueprint") or {}); blueprint["confirmed"] = False
                    exam_state["blueprint"] = blueprint
                    conn.execute("UPDATE generation_exam_state SET version=%s,state=%s::jsonb WHERE exam_id=%s",
                        (scoped[0] + 1, json.dumps(exam_state, ensure_ascii=False), row[2]))
            if message_id: self._upload_reply(conn, session_id, row[0], message_id, "APPLIED",
                workflow["summary"])
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                (json.dumps(state, ensure_ascii=False), session_id))
        self.read_sources_after_parse(session_id)
        return True

    def fail_task(self, session_id, status, error, message_id=None, *, expected_task_id=None):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            if not row: return
            if expected_task_id is not None and (row[1].get("task") or {}).get("id") != expected_task_id:
                return
            state = dict(row[1]); state["task"] = {**state.get("task", {}), "status": status,
                "stage": status.lower(), "error": error}
            if message_id:
                summary = "参考卷结构解析已取消；原件和命题要求已保留。" if status == "CANCELLED" else \
                    "参考卷结构解析失败；原件和命题要求已保留，未生成空白卷。"
                self._upload_reply(conn, session_id, row[0], message_id, status, summary)
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                (json.dumps(state, ensure_ascii=False), session_id))

    @staticmethod
    def _upload_reply(conn, session_id, version, message_id, status, summary):
        execution = {"status": status, "summary": summary, "version": version + 1}
        user = conn.execute("SELECT message FROM workbench_messages WHERE message_id=%s AND session_id=%s FOR UPDATE",
            (message_id, session_id)).fetchone()
        if not user: return
        conn.execute("UPDATE workbench_messages SET message=%s::jsonb WHERE message_id=%s",
            (json.dumps({**user[0], "execution": execution}, ensure_ascii=False), message_id))
        reply = {"id": "assistant:" + message_id, "role": "assistant", "text": summary,
            "created_at": datetime.now(timezone.utc).isoformat(), "execution": execution}
        conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) "
            "VALUES (%s,%s,%s,'',%s::jsonb) ON CONFLICT(message_id) DO NOTHING",
            (reply["id"], session_id, version, json.dumps(reply, ensure_ascii=False)))
