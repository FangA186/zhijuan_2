"""Generation job lifecycle. HTTP reads never perform model work."""
from __future__ import annotations

import copy
import uuid
from typing import Any

from ..api.repositories import PostgresJobRepository
from ..api.store import store, store_for_exam
from .blueprint_service import BlueprintService
from .job_contracts import AcceptError, _now
from .generation_mode import generation_mode, validate_job_mode, verify_mode_replay
from .template_generation import verify_current_template
from services.template_search.policy import UploadedReferenceRequired
from services.api.job_attempts import prepare_resume


class GenerationJobService:
    _repository: Any = None  # Tests may inject a fake; production defaults to PostgreSQL.

    @classmethod
    def repository(cls):
        return cls._repository if cls._repository is not None else PostgresJobRepository()

    @staticmethod
    def _public(job: dict[str, Any] | None) -> dict[str, Any] | None:
        if job is None:
            return None
        return {key: copy.deepcopy(value) for key, value in job.items() if key not in {"spec_snapshot", "plan_snapshot", "reference_layout_snapshot", "native_layout_overlay", "workbench_session_id", "run_refs", "budget_snapshot", "activity", "activity_seq", "activity_dropped", "failed_generation_retries", "abandoned_generation_attempts", "native_shape_repairs"}}

    @classmethod
    def start_job(cls, exam_id: str = "current") -> dict[str, Any]:
        """Legacy direct creation; HTTP callers use accept_job."""
        bp = BlueprintService.get_blueprint(exam_id)
        state = store if exam_id == "current" else store_for_exam(exam_id)
        spec = state.get_canonical_spec()
        verify_current_template(spec, bp.get("template_snapshot"), exam_id=exam_id)
        if not bp.get("confirmed") or not bp.get("slots"):
            raise ValueError("A confirmed blueprint with slots is required")
        spec_revision = state.get_spec_revision()
        if spec_revision is None or bp.get("spec_revision") != spec_revision:
            raise ValueError("Blueprint spec_revision does not match the current specification")
        slots = [{**copy.deepcopy(slot), "status": "PENDING"} for slot in bp["slots"]]
        job = {
            "job_id": str(uuid.uuid4()), "exam_id": exam_id,
            "revision": bp["revision"], "spec_revision": spec_revision,
            "status": "QUEUED", "version": 1, "total_slots": len(slots),
            "completed_slots": 0, "tokens_used": None, "estimated_cost_cny": None,
            "usage_status": "UNKNOWN", "started_at": None, "updated_at": _now(),
            "slots": slots, "logs": [],
            "generation_mode": generation_mode(spec), "spec_snapshot": copy.deepcopy(spec),
            "plan_snapshot": copy.deepcopy(bp),
        }
        return cls._public(cls.repository().create(job))

    @classmethod
    def accept_job(cls, exam_id: str = "current", *, reference_layout_snapshot=None, workbench_session_id=None) -> dict[str, Any]:
        """Admission chain for start_generation_job (C5 contract).

        Order: current range & If-Match (route) -> confirmed blueprint ->
        idempotent replay (same spec_revision+plan_hash returns the existing
        job in any state; zero side effects, never bills) -> real readiness ->
        advisory lock re-check of the persisted blueprint ->
        single transaction writing job + outbox.
        The HTTP thread never calls a model.
        """
        bp = BlueprintService.get_blueprint(exam_id)
        if not bp or not bp.get("confirmed"):
            raise AcceptError(409, "PLAN_NOT_CONFIRMED", "请先生成并确认蓝图")
        state = store if exam_id == "current" else store_for_exam(exam_id)
        spec_revision = state.get_spec_revision()
        if spec_revision is None or bp.get("spec_revision") != spec_revision:
            raise AcceptError(412, "ETAG_MISMATCH", "蓝图与当前规格版本不一致，请重新加载")
        plan_hash = bp.get("plan_hash")
        if not plan_hash:
            raise AcceptError(409, "PLAN_NOT_CONFIRMED", "蓝图缺少 plan_hash，请重新生成并确认")
        spec = state.get_canonical_spec()
        try:
            verify_current_template(spec, bp.get("template_snapshot"), exam_id=exam_id)
        except UploadedReferenceRequired as exc:
            raise AcceptError(422, 'REFERENCE_UPLOAD_REQUIRED', str(exc)) from exc
        except ValueError as exc:
            raise AcceptError(409, "TEMPLATE_CONFIRMATION_STALE", str(exc)) from exc
        if reference_layout_snapshot and not workbench_session_id: raise AcceptError(422, "REFERENCE_LAYOUT_SESSION_REQUIRED", "锁定版式任务缺少工作会话绑定")

        existing = cls.repository().find_by_plan(exam_id, spec_revision, plan_hash)
        if existing is not None:
            verify_mode_replay(existing, spec)
            if reference_layout_snapshot and (existing.get("reference_layout_snapshot") != reference_layout_snapshot or existing.get("workbench_session_id") != workbench_session_id):
                raise AcceptError(409, "REFERENCE_LAYOUT_CHANGED", "同一蓝图已有不同锁定版式任务，请先核对旧任务")
            return cls._public(copy.deepcopy(existing))

        readiness = cls.runtime_readiness()
        if not readiness.get("ready"):
            reason_codes = readiness.get("reason_codes") or ["NOT_CONFIGURED"]
            raise AcceptError(503, "GENERATION_NOT_READY", "生成服务尚未就绪，暂不能开始出题",
                              reason_codes=reason_codes)

        slots = [{**copy.deepcopy(slot), "status": "PENDING"} for slot in bp["slots"]]
        job = {
            "job_id": str(uuid.uuid4()), "exam_id": exam_id,
            "revision": bp["revision"], "spec_revision": spec_revision,
            "status": "QUEUED", "version": 1, "total_slots": len(slots),
            "completed_slots": 0, "tokens_used": None, "estimated_cost_cny": None,
            "usage_status": "UNKNOWN", "started_at": None, "updated_at": _now(),
            "slots": slots, "logs": [],
            "generation_mode": generation_mode(spec), "spec_snapshot": copy.deepcopy(spec),
            "plan_snapshot": copy.deepcopy(bp),
            **({"reference_layout_snapshot": copy.deepcopy(reference_layout_snapshot), "workbench_session_id": workbench_session_id}
               if reference_layout_snapshot else {}),
        }
        return cls._public(cls.repository().create(job))

    @classmethod
    def replay_job(cls, exam_id: str = "current") -> dict[str, Any] | None:
        """Look up the existing job for the current confirmed blueprint.

        Used after a lost 202 response: never creates anything and never
        touches the budget proxy.
        """
        bp = BlueprintService.get_blueprint(exam_id)
        if not bp or not bp.get("confirmed"):
            return None
        state = store if exam_id == "current" else store_for_exam(exam_id)
        spec_revision = state.get_spec_revision()
        plan_hash = bp.get("plan_hash")
        if spec_revision is None or not plan_hash:
            return None
        job = cls.repository().find_by_plan(exam_id, spec_revision, plan_hash)
        if job is not None: verify_mode_replay(job, state.get_canonical_spec())
        return cls._public(copy.deepcopy(job)) if job is not None else None

    @classmethod
    def runtime_readiness(cls) -> dict[str, Any]:
        """Delegate to the C1 readiness probe; fail closed when unavailable."""
        try:
            from ..api.health import runtime_readiness
            result = runtime_readiness()
            if isinstance(result, dict) and isinstance(result.get("ready"), bool):
                return result
        except Exception:
            pass
        return {"ready": False, "configured": False, "checked_at": None,
                "reason_codes": ["NOT_CONFIGURED"], "components": {}}

    @classmethod
    def get_current_job(cls, exam_id: str = "current") -> dict[str, Any] | None:
        job = cls.repository().get(exam_id)
        if not job:
            return None
        state = store if exam_id == "current" else store_for_exam(exam_id)
        plan = state.get_blueprint()
        if (job.get("spec_revision") != state.get_spec_revision()
                or job.get("revision") != plan.get("revision")
                or job.get("plan_snapshot", {}).get("plan_hash") != plan.get("plan_hash")):
            return None
        return cls._public(job)

    @classmethod
    def _transition(cls, exam_id: str, allowed: set[str], status: str, dispatch: bool = False, job: dict | None = None) -> dict[str, Any]:
        repo = cls.repository()
        job = job or repo.get(exam_id)
        if not job:
            raise ValueError("No generation job found")
        if job["status"] not in allowed:
            raise ValueError(f"Cannot transition {job['status']} to {status}")
        previous = job["version"]
        job["status"] = status
        job["updated_at"] = _now()
        job["logs"].append({"timestamp": job["updated_at"], "role": "system", "level": "info", "message": status})
        return cls._public(repo.replace(job, previous, dispatch=dispatch))

    @classmethod
    def pause_job(cls, exam_id: str = "current") -> dict[str, Any]:
        return cls._transition(exam_id, {"QUEUED", "RUNNING"}, "PAUSED")

    @classmethod
    def resume_job(cls, exam_id: str = "current") -> dict[str, Any]:
        job = cls.repository().get(exam_id)
        if not job or job.get("status") not in {"PAUSED", "RECONCILING"}:
            raise ValueError(f"Job is not in an allowed state ({job.get('status') if job else 'none'})")
        if validate_job_mode(job) == 'student_only' and job.get('workbench_session_id'):
            from services.workbench.generation_retry_evidence import assert_safe_paused_resume
            assert_safe_paused_resume(job)
        prepare_resume(job)
        return cls._transition(exam_id, {"PAUSED", "RECONCILING"}, "QUEUED", dispatch=True, job=job)

    @classmethod
    def cancel_job(cls, exam_id: str = "current") -> dict[str, Any]:
        return cls._transition(exam_id, {"QUEUED", "RUNNING", "PAUSED", "RECONCILING"}, "CANCELLED")

    @classmethod
    def step_job(cls, exam_id: str = "current", slot_id: str | None = None) -> dict[str, Any]:
        raise RuntimeError("Manual job steps are disabled; the worker owns execution")

    @classmethod
    async def stream_job_events(cls, exam_id: str = "current"):
        from .job_events import stream_job_events
        async for event in stream_job_events(cls, exam_id):
            yield event
