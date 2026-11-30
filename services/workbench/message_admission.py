"""Version-fenced workbench message admission, including explicit original-file references."""
import copy
import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from .file_references import reference_selection, bind_reference_digest, set_file_references
from .file_reference_admission import resolve_existing_references, automatic_supplementary_ids


class WorkbenchMessageAdmissionMixin:
    def admit_message(self, session_id, version, message_id, text, role, *, template_completion=None, referenced_file_ids=None):
        ids, _ = reference_selection(referenced_file_ids)
        now = datetime.now(timezone.utc).isoformat()
        digest = hashlib.sha256(json.dumps([session_id, version, text, role], ensure_ascii=False).encode()).hexdigest()
        digest = bind_reference_digest(digest, ids)
        job_id = str(uuid4())
        message = {"id": message_id, "role": "user", "text": text, "created_at": now,
                   "view_role": role, "execution": {"status": "PENDING", "summary": "正在处理指令", "version": version}}
        job = {"job_id": job_id, "job_kind": "workbench_message", "exam_id": f"workbench:{job_id}",
            "status": "QUEUED", "version": 1, "created_at": now, "updated_at": now,
            "deadline_utc": (datetime.now(timezone.utc) + timedelta(minutes=10)).isoformat(),
            "session_id": session_id, "session_version": version + 1, "message_id": message_id,
            "request_hash": digest, "operation": None, "result": None}
        if template_completion is not None:
            job.update(template_completion=copy.deepcopy(template_completion), max_calls=1,
                queue_deadline_utc=(datetime.now(timezone.utc)+timedelta(hours=24)).isoformat())
            digest = hashlib.sha256(json.dumps([digest, template_completion], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
            job['request_hash'] = digest
        from .repository import WorkbenchConflict
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            prior = conn.execute("SELECT request_hash FROM workbench_messages WHERE message_id=%s", (message_id,)).fetchone()
            if prior:
                if prior[0] != digest: raise ValueError("Idempotency-Key 已用于不同消息")
            else:
                row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
                if not row: return None
                if row[0] != version: raise WorkbenchConflict("会话已更新，请重新读取后再发送")
                from .workflow_policy import workflow_busy
                if workflow_busy(row[1]): raise WorkbenchConflict("当前会话整卷流程仍在执行或待核对")
                task = row[1].get("task") or {}
                job_row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                                       (task["id"],)).fetchone() if task.get("id") else None
                task_status = job_row[0].get("status") if job_row else task.get("status")
                if template_completion is not None and task_status == 'RECONCILING':
                    raise WorkbenchConflict('当前调用仍待对账，不能新增模板补齐调用')
                active = task_status in {"QUEUED", "RUNNING"}
                if active: raise WorkbenchConflict("当前指令或解析任务仍在执行，请等待或先核对状态")
                if template_completion is not None:
                    draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE', (session_id,)).fetchone()
                    job['base_spec_revision'] = (draft[0] if draft else {}).get('spec_revision', 0)
                automatic = automatic_supplementary_ids(conn, session_id, row[1])
                selected, _ = reference_selection(list(dict.fromkeys([*ids, *automatic])))
                if row[1].get('material_text_overrides'):
                    job['material_text_overrides'] = copy.deepcopy(row[1]['material_text_overrides'])
                if selected:
                    set_file_references(job, message, resolve_existing_references(conn, session_id, selected))
                conn.execute("INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) VALUES (%s,%s,%s,%s,%s::jsonb)",
                             (message_id, session_id, version, digest, json.dumps(message, ensure_ascii=False)))
                conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES (%s,%s,%s,'PENDING','{}'::jsonb)",
                             (message_id, session_id, version))
                conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)",
                             (job["exam_id"], json.dumps(job)))
                conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING",
                             (job_id,))
                stage = 'planning' if template_completion is not None else 'routing'
                state = dict(row[1]); state["task"] = {"id": job_id, "status": "QUEUED", "stage": stage, "progress": 0}
                state.pop('interruption', None)
                if template_completion is not None:
                    state['workflow'] = {'stage': 'specification', 'draft': template_completion['args']['changes'],
                        'summary': '正在由规划AI补齐未知题型和分值；尚未开始命题。'}
                conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                             (json.dumps(state), session_id))
        return self.get(session_id)

