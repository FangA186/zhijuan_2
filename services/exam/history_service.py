"""Search and restore persisted generated-paper history as a new review-required draft."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone
from uuid import uuid4

from services.api.repositories import PostgresJobRepository
from .spec_validation import validate_spec

ACTIVE = {"QUEUED", "RUNNING", "PAUSED", "RECONCILING", "CANCEL_REQUESTED", "CANCELLING"}


class HistoryService:
    @staticmethod
    def search(query="", limit=20, repository=None):
        repo = repository or PostgresJobRepository()
        with repo.psycopg.connect(repo.dsn) as conn:
            rows = conn.execute("SELECT snapshot FROM generation_job_history WHERE exam_id='current' "
                "UNION ALL SELECT snapshot FROM generation_jobs WHERE exam_id='current'").fetchall()
        items, seen = [], set()
        for (job,) in rows:
            if job.get("job_id") in seen or job.get("status") != "COMPLETED": continue
            seen.add(job["job_id"])
            spec = job.get("spec_snapshot") or {}
            title = spec.get("title") or "历史试卷"
            if query and query.casefold() not in title.casefold(): continue
            items.append({"job_id": job["job_id"], "title": title, "status": job["status"],
                "created_at": job.get("updated_at"), "question_count": job.get("total_slots", 0),
                "spec_revision": job.get("spec_revision"), "restorable": bool(job.get("plan_snapshot"))})
        return sorted(items, key=lambda item: item.get("created_at") or "", reverse=True)[:limit]

    @staticmethod
    def restore(job_id, repository=None, idempotency_key=None):
        repo = repository or PostgresJobRepository()
        new_id, previous_id = str(uuid4()), None
        with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('current',0))")
            history = conn.execute("SELECT snapshot FROM generation_job_history WHERE job_id=%s AND exam_id='current' FOR UPDATE",
                                   (job_id,)).fetchone()
            current_target = conn.execute("SELECT snapshot FROM generation_jobs WHERE exam_id='current' FOR UPDATE").fetchone()
            if current_target and current_target[0].get("restored_from_job_id") == job_id and \
                    current_target[0].get("restore_command_id") == idempotency_key:
                existing = current_target[0]
                return {"job_id": existing["job_id"], "previous_job_id": existing.get("restored_previous_job_id"),
                    "restored_from_job_id": job_id, "spec_revision": existing["spec_revision"],
                    "question_count": existing.get("total_slots", 0)}
            target = history[0] if history else current_target[0] if current_target and current_target[0].get("job_id") == job_id else None
            if not target or target.get("status") != "COMPLETED" or not target.get("plan_snapshot"):
                raise ValueError("历史试卷不存在、未完成或缺少已保存蓝图")
            active = current_target[0] if current_target else None
            if active and active.get("status") in ACTIVE: raise ValueError("当前试卷任务仍在执行或待对账")
            rows = conn.execute("SELECT slot_id,candidate FROM generation_job_results WHERE job_id=%s ORDER BY slot_id",
                                (job_id,)).fetchall()
            if not rows or len(rows) != target.get("total_slots"):
                raise ValueError("历史试卷题目结果不完整，不能恢复")
            state_row = conn.execute("SELECT version,state FROM generation_exam_state WHERE exam_id='current' FOR UPDATE").fetchone()
            state = copy.deepcopy(state_row[1]) if state_row else {}
            if active:
                previous_id = active["job_id"]
                conn.execute("INSERT INTO generation_job_history(job_id,exam_id,snapshot) VALUES (%s,'current',%s::jsonb) ON CONFLICT DO NOTHING",
                             (previous_id, json.dumps(active)))
            spec = copy.deepcopy(target["spec_snapshot"])
            spec.pop("status", None)
            validate_spec(spec, require_scope_confirmation=True)
            spec_revision = max(int(state.get("spec_revision", 0)), int(target.get("spec_revision", 0))) + 1
            plan = copy.deepcopy(target["plan_snapshot"])
            plan["spec_revision"] = spec_revision
            job = copy.deepcopy(target)
            job.update(job_id=new_id, exam_id="current", status="COMPLETED", version=1,
                spec_revision=spec_revision, revision=plan.get("revision"), plan_snapshot=plan,
                updated_at=datetime.now(timezone.utc).isoformat(),
                restored_from_job_id=job_id, restore_command_id=idempotency_key,
                restored_previous_job_id=previous_id, restore_requires_review=True, usage_status="historical")
            slot_by_id = {slot["slot_id"]: slot for slot in job.get("slots", [])}
            candidates = []
            for slot_id, candidate in rows:
                slot = slot_by_id.get(slot_id)
                if not slot: raise ValueError("历史题目与蓝图槽位不一致")
                slot.update(status="REVIEW_REQUIRED", question_revision_id=f"{new_id}:{slot_id}:restore:1")
                candidates.append(copy.deepcopy(candidate))
                validation = {"overall_status": "REVIEW", "checks": [],
                    "reason": "历史恢复为新版本后须重新检查；旧检查与审批不沿用。"}
                conn.execute("INSERT INTO generation_job_results(job_id,slot_id,candidate,validation,revision) VALUES (%s,%s,%s::jsonb,%s::jsonb,1)",
                    (new_id, slot_id, json.dumps(candidate), json.dumps(validation, ensure_ascii=False)))
            job["completed_slots"] = len(rows)
            state.update(spec=spec, sidecar={}, spec_revision=spec_revision, slots=plan["slots"],
                blueprint=plan, candidates=candidates, candidate_spec_revision=spec_revision,
                candidate_plan_revision=plan.get("revision"), validation={}, adjudications={})
            next_state_version = (state_row[0] if state_row else 0) + 1
            conn.execute("INSERT INTO generation_exam_state(exam_id,version,state) VALUES ('current',%s,%s::jsonb) "
                "ON CONFLICT(exam_id) DO UPDATE SET version=EXCLUDED.version,state=EXCLUDED.state",
                (next_state_version, json.dumps(state, ensure_ascii=False)))
            conn.execute("INSERT INTO generation_exam_revisions(exam_id,spec_revision) VALUES ('current',%s) "
                "ON CONFLICT(exam_id) DO UPDATE SET spec_revision=EXCLUDED.spec_revision", (spec_revision,))
            conn.execute("INSERT INTO generation_jobs(exam_id,snapshot) VALUES ('current',%s::jsonb) "
                "ON CONFLICT(exam_id) DO UPDATE SET snapshot=EXCLUDED.snapshot", (json.dumps(job, ensure_ascii=False),))
        return {"job_id": new_id, "previous_job_id": previous_id, "restored_from_job_id": job_id,
                "spec_revision": spec_revision, "question_count": len(rows)}
