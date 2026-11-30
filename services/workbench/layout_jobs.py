"""Durable local-only reference-layout extraction jobs."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from uuid import uuid4

ACTIVE = {"QUEUED", "RUNNING"}


class LayoutJobRepository:
    def __init__(self, jobs=None):
        from services.api.repositories import PostgresJobRepository
        self.jobs = jobs or PostgresJobRepository()
        self.dsn, self.psycopg = self.jobs.dsn, self.jobs.psycopg

    def admit(self, session_id, template_id, source_sha256, key, target_version):
        digest = hashlib.sha256(json.dumps([session_id, template_id, source_sha256], separators=(",", ":")).encode()).hexdigest()
        now = datetime.now(timezone.utc)
        job_id = str(uuid4())
        job = {"job_id": job_id, "job_kind": "reference_layout", "exam_id": f"reference-layout:{job_id}",
            "session_id": session_id, "template_id": template_id, "source_sha256": source_sha256,
            "request_key": key, "request_hash": digest, "session_target_version": target_version,
            "status": "QUEUED", "stage": "queued", "version": 1, "created_at": now.isoformat(),
            "updated_at": now.isoformat(), "deadline_utc": (now + timedelta(minutes=5)).isoformat()}
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("layout:" + key,))
            prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='reference_layout' AND snapshot->>'request_key'=%s FOR UPDATE", (key,)).fetchone()
            if prior:
                if prior[0].get("request_hash") != digest: raise ValueError("Idempotency-Key 已用于不同版式来源")
                return prior[0]
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            session = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            if not session: return None
            if session[0] != target_version:
                from .repository import WorkbenchConflict
                raise WorkbenchConflict("工作会话版本已变化")
            active = conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='reference_layout' AND snapshot->>'session_id'=%s AND snapshot->>'status'=ANY(%s) LIMIT 1 FOR UPDATE", (session_id, list(ACTIVE))).fetchone()
            if active: raise RuntimeError("版式提取任务仍在执行")
            state = dict(session[1]); previous = state.get("reference_layout")
            if previous:
                history = list(state.get("reference_layout_history") or [])
                history.append(previous)
                state["reference_layout_history"] = history[-10:]
            state["reference_layout"] = {"template_id": template_id, "source_sha256": source_sha256,
                "status": "PREPARING", "job_status": "QUEUED", "job_id": job_id,
                "updated_at": now.isoformat()}
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)", (job["exam_id"], json.dumps(job)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING", (job_id,))
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                (json.dumps(state, ensure_ascii=False), session_id))
        return job

    def update_session_layout(self, session_id, template_id, source_sha256, value, expected_version=None):
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            if not row: return False
            if expected_version is not None and row[0] != expected_version: return False
            state = dict(row[1]); current = state.get("reference_layout") or {}
            if current and (current.get("template_id") != template_id or current.get("source_sha256") != source_sha256): return False
            if current and current.get("layout_hash") != value.get("layout_hash"):
                history = list(state.get("reference_layout_history") or [])
                history.append(current)
                state["reference_layout_history"] = history[-10:]
            state["reference_layout"] = value
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s", (json.dumps(state, ensure_ascii=False), session_id))
            return True

    def latest_for_session(self, session_id):
        with self.psycopg.connect(self.dsn) as conn:
            row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='reference_layout' AND snapshot->>'session_id'=%s ORDER BY (snapshot->>'created_at')::timestamptz DESC LIMIT 1", (session_id,)).fetchone()
        return row[0] if row else None

    def requeue_local_reconciling(self, limit=20):
        count = 0
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            rows = conn.execute("SELECT exam_id,snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='reference_layout' "
                "AND snapshot->>'status'='RECONCILING' ORDER BY (snapshot->>'updated_at')::timestamptz "
                "LIMIT %s FOR UPDATE SKIP LOCKED", (limit,)).fetchall()
            for exam_id, job in rows:
                job.update(status="QUEUED", stage="queued", updated_at=datetime.now(timezone.utc).isoformat(),
                    version=job["version"] + 1)
                conn.execute("UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s",
                    (json.dumps(job), exam_id))
                conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                    (job["job_id"], f"dispatch:{job['version']}"))
                count += 1
        return count

    def admit_adaptation(self, session_id, target_version, source_hash, layout_hash, key):
        from services.exam.question_revisions import edit_revision_token
        from .layout_workflow import request_hash
        digest = request_hash([session_id, source_hash, layout_hash])
        now = datetime.now(timezone.utc); job_id = str(uuid4())
        job = {"job_id": job_id, "job_kind": "reference_layout_adaptation",
            "exam_id": f"reference-layout-adapt:{job_id}", "session_id": session_id,
            "request_key": key, "request_hash": digest, "status": "QUEUED", "stage": "queued",
            "version": 1, "created_at": now.isoformat(), "updated_at": now.isoformat(), "overflow_items": []}
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("layout-adapt:" + key,))
            prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_kind'='reference_layout_adaptation' AND snapshot->>'request_key'=%s FOR UPDATE", (key,)).fetchone()
            if prior:
                if prior[0].get("request_hash") != digest: raise ValueError("Idempotency-Key 已用于不同版式适配")
                return prior[0]
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))", ("workbench:" + session_id,))
            row = conn.execute("SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE", (session_id,)).fetchone()
            if not row: return None
            if row[0] != target_version: raise RuntimeError("工作会话版本已变化")
            state = dict(row[1]); record = dict(state.get("reference_layout") or {})
            if (record.get("status") != "LOCKED" or record.get("source_sha256") != source_hash
                    or record.get("layout_hash") != layout_hash or not (record.get("fit_report") or {}).get("overflow")):
                raise RuntimeError("当前锁定版式没有可适配的溢出题")
            active = conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='reference_layout_adaptation' "
                "AND snapshot->>'session_id'=%s AND snapshot->>'status'=ANY(%s) LIMIT 1 FOR UPDATE",
                (session_id, ["QUEUED", "RUNNING", "RECONCILING"])).fetchone()
            if active: raise RuntimeError("版式适配仍在执行或待核对")
            task = state.get("task") or {}; generation = conn.execute(
                "SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE", (task.get("id"),)).fetchone()
            if not generation or generation[0].get("status") != "COMPLETED": raise RuntimeError("当前题目任务尚未完成")
            template_to_slot = {}
            material_to_slot = {}
            def collect(slots, parent_id=None):
                for slot in slots:
                    actual = parent_id or slot.get("slot_id")
                    if slot.get("material_group_id"):
                        material_to_slot[slot["material_group_id"]] = actual
                    children = slot.get("child_slots") or []
                    if children: collect(children, actual)
                    elif slot.get("template_slot_id"):
                        template_to_slot[slot["template_slot_id"]] = actual
            collect((generation[0].get("plan_snapshot") or {}).get("slots") or [])
            job.update(generation_job_id=task["id"], template_id=record["template_id"],
                source_sha256=source_hash, layout_hash=layout_hash)
            bindings = {b.get("question_ref"): b for b in record.get("question_bindings", [])}
            material_bindings = {b.get("content_ref"): b for b in record.get("material_group_bindings", [])}
            attempts = dict(record.get("adaptation_attempts") or {}); grouped = {}
            for overflow in record["fit_report"]["overflow"]:
                ref = overflow.get("question_id"); binding = bindings.get(ref)
                material_binding = material_bindings.get(ref)
                if not binding and not material_binding: raise RuntimeError("溢出区域没有显式题目或材料组绑定")
                grouped.setdefault(ref, {"binding": binding, "material_binding": material_binding, "reports": []})["reports"].append(overflow)
            for ref, entry in grouped.items():
                attempt = int(attempts.get(ref, 0))
                if attempt >= 2: raise RuntimeError(f"题区{ref}已达到两次内容适配上限")
                binding = entry["binding"]; material_binding = entry["material_binding"]
                template_id = binding.get("template_slot_id") if binding else None
                slot_id = (template_to_slot.get(template_id) if binding else
                    material_to_slot.get(material_binding["generation_material_group_id"]))
                if not slot_id: raise RuntimeError("结构题号未映射到生成槽位")
                result = conn.execute("SELECT candidate,revision FROM generation_job_results WHERE job_id=%s AND slot_id=%s FOR UPDATE",
                    (task["id"], slot_id)).fetchone()
                if not result: raise RuntimeError("溢出题的已生成版本不存在")
                token = edit_revision_token(task["id"], slot_id, result[1], result[0])
                capacity = min((item.get("content_capacity") or {} for item in entry["reports"]),
                    key=lambda value: value.get("max_line_count_estimate", 0))
                job["overflow_items"].append({"question_ref": ref, "template_slot_id": template_id,
                    "generation_slot_id": slot_id,
                    "structure_question_id": binding.get("structure_question_id") if binding else None,
                    "material_group_id": material_binding.get("generation_material_group_id") if material_binding else None,
                    "is_material": material_binding is not None, "local_id": result[0]["public"]["local_id"],
                    "expected_edit_revision": token, "content_capacity": capacity, "attempt": attempt + 1})
                attempts[ref] = attempt + 1
            record["adaptation_attempts"] = attempts
            record["adaptation"] = {"job_id": job_id, "status": "QUEUED",
                "question_refs": [item["question_ref"] for item in job["overflow_items"]],
                "attempts": attempts, "max_attempts": 2}
            state["reference_layout"] = record
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)", (job["exam_id"], json.dumps(job)))
            conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING", (job_id,))
            conn.execute("UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s",
                (json.dumps(state, ensure_ascii=False), session_id))
        return job

    def register_assets(self, session_id, template_id, version, assets, *, kind="generated"):
        if kind != "generated": raise ValueError("版式候选预览不能注册为学生文件")
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            for asset in assets:
                file = {"id": asset["asset_id"], "kind": kind, "name": asset["filename"],
                    "media_type": asset["media_type"], "template_id": template_id,
                    "version": version, "status": "READY"}
                if kind == "generated": file.update(job_id=template_id, audience="student")
                conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,version,file) VALUES (%s,%s,%s,%s,%s::jsonb) ON CONFLICT(file_id) DO NOTHING",
                    (asset["asset_id"], session_id, kind, version, json.dumps(file, ensure_ascii=False)))

    def start(self, job):
        current = self.jobs.get_by_job_id(job["job_id"])
        if not current or current["status"] != "QUEUED": return None
        current.update(status="RUNNING", stage="extracting", started_at=datetime.now(timezone.utc).isoformat(), version=current["version"] + 1)
        return self.jobs.replace(current, current["version"] - 1)

    def finish(self, job, status, *, layout=None, error=None):
        current = self.jobs.get_by_job_id(job["job_id"])
        if not current or current["status"] != "RUNNING": return None
        current.update(status=status, stage="done" if status == "COMPLETED" else "failed", updated_at=datetime.now(timezone.utc).isoformat(), version=current["version"] + 1)
        if layout is not None: current["layout"] = layout
        if error: current["error"] = error[:500]
        return self.jobs.replace(current, current["version"] - 1)
