"""Queue worker for strict command routing and existing service execution."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
import re

from services.api.repositories import PostgresJobRepository
from services.api.store import store
from services.api.store import store_for_exam
from services.exam.spec_service import SpecService
from .command_runtime import WorkbenchCommandRuntime
from .commands import execute
from .repository import WorkbenchRepository
from .file_references import without_reference_labels
from .command_authority import explicit_undo as _explicit_undo
from .control_fence import settle_interruption


def _replace(repo, job_id, **changes):
    job = repo.get_by_job_id(job_id)
    if not job: return None
    expected = job["version"]
    job.update(changes, version=expected + 1, updated_at=datetime.now(timezone.utc).isoformat())
    try: return repo.replace(job, expected)
    except RuntimeError: return repo.get_by_job_id(job_id)


def _context(repo, job):
    session = WorkbenchRepository(repo).get(job["session_id"])
    if not session: raise ValueError("工作会话不存在")
    state = store if session["exam_id"] == "current" else store_for_exam(session["exam_id"])
    session["spec"] = SpecService.get_spec(session["exam_id"])
    session["spec_revision"] = state.get_spec_revision()
    if job.get('file_references'): session['file_references'] = job['file_references']
    session["structure"] = session["state"].get("structure")
    session["workflow"] = session["state"].get("workflow")
    return session


def _finish(repo, job, status, summary, invalidated=None, task=None, action=None, undo=None,
            diagnostic_code=None, failure_stage=None):
    if settle_interruption(repo, job): return
    if diagnostic_code:
        action = {**(action or {}), "error_code": diagnostic_code}
        task = {"id": job["job_id"], "status": status, "stage": failure_stage or "failed",
            "progress": None, "error_code": diagnostic_code}
    WorkbenchRepository(repo).save_command_output(job["session_id"], job["message_id"], status,
        summary, invalidated=invalidated, task=task, action=action, undo=undo)
    if diagnostic_code:
        _replace(repo, job["job_id"], status="FAILED", stage=failure_stage or "failed",
            error=diagnostic_code, diagnostic_code=diagnostic_code, result_status=status)
    else:
        _replace(repo, job["job_id"], status="COMPLETED", stage="done", error=None, result_status=status)


def _safe_diagnostic(phase, exc):
    name = re.sub(r"[^A-Za-z0-9]", "", type(exc).__name__)[:48].upper() or "UNKNOWN"
    return f"WORKBENCH_COMMAND_{phase.upper()}_{name}"


def _reconciling_diagnostic(repo, job, code):
    task = {"id": job["job_id"], "status": "RECONCILING", "stage": "reconciling",
        "progress": None, "error_code": code}
    WorkbenchRepository(repo).save_command_output(job["session_id"], job["message_id"], "PENDING",
        "运行结果未知，正在只读对账。诊断码：" + code, task=task, action={"error_code": code})


def _execute_result(repo, job, context, payload):
    if settle_interruption(repo, job): return
    try:
        import json
        if payload["operation"] == "undo":
            if not _explicit_undo(job["teacher_text"]):
                return _finish(repo, job, "REJECTED", "撤销需要你在本条指令中明确提出；没有执行任何更改。")
            workbench = WorkbenchRepository(repo)
            action = workbench.undoable(job["session_id"])
            if not action: raise ValueError("没有可安全撤销的工作台修改")
            from .commands import apply_undo
            version = apply_undo(workbench, job["session_id"], context["version"], action)
            workbench.finish_undo(job["session_id"], action["command_id"], version,
                "undo:" + job["message_id"], "assistant:" + job["message_id"], source_message_id=job["message_id"])
            _replace(repo, job["job_id"], status="COMPLETED", stage="done", result_status="APPLIED")
            return
        args = json.loads(payload["arguments_json"])
        if payload["operation"] == "clarify": args["summary"] = payload["reply"]
        result = execute(payload["operation"], args, job["teacher_text"], context, job["message_id"],
                         WorkbenchRepository(repo))
        _finish(repo, job, *result)
    except Exception as exc:
        _finish(repo, job, "REJECTED", str(exc)[:500])


def run_workbench_message(job_id, *, repository=None, runtime=None):
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    if not job or job.get("job_kind") != "workbench_message" or job["status"] != "QUEUED": return
    if job.get('template_completion'):
        from .completion_worker import run_template_completion
        return run_template_completion(job_id, repository=repo, runtime=runtime)
    workbench = WorkbenchRepository(repo).get(job["session_id"])
    if not workbench: _replace(repo, job_id, status="FAILED", stage="failed", error="工作会话不存在"); return
    user = next((item for item in workbench["messages"] if item["id"] == job["message_id"]), None)
    if not user: _replace(repo, job_id, status="FAILED", stage="failed", error="用户消息不存在"); return
    if user.get("execution", {}).get("status") != "PENDING":
        _replace(repo, job_id, status="COMPLETED", stage="done", result_status=user["execution"]["status"])
        return
    job = _replace(repo, job_id, teacher_text=without_reference_labels(user["text"], job.get("file_references")), status="RUNNING", stage="routing",
                   started_at=datetime.now(timezone.utc).isoformat())
    try:
        context = _context(repo, job)
    except Exception as exc:
        code = _safe_diagnostic("preparation", exc)
        _finish(repo, job, "FAILED", "工作台命令准备失败；没有执行业务修改。",
            diagnostic_code=code, failure_stage="preparation_failed")
        return
    job = _replace(repo, job_id, base_spec_revision=context.get("spec_revision")) or job
    agent = runtime or WorkbenchCommandRuntime()
    def emit(event):
        if event.get("event") == "hermes_run_admitted":
            _replace(repo, job_id, hermes_run_id=event.get("run_id"), hermes_output_valid=None)
        elif event.get("event") == "hermes_run_completed":
            _replace(repo, job_id, hermes_output_valid=event.get("output_valid") is True,
                     usage=event.get("usage") or {})
    try:
        result = agent.run(job, context, user["text"], emit,
            lambda: (repo.get_by_job_id(job_id) or {}).get("stop_requested", False))
    except Exception as exc:
        current = repo.get_by_job_id(job_id) or job
        code = _safe_diagnostic("runtime", exc)
        state = "RECONCILING" if current.get("hermes_run_id") and current.get("hermes_output_valid") is None else "FAILED"
        if state == "FAILED":
            _finish(repo, job, state, "命令解释运行失败；没有执行业务修改。",
                diagnostic_code=code, failure_stage="runtime_failed")
        else:
            _replace(repo, job_id, status=state, stage="reconciling", error=code, diagnostic_code=code)
            _reconciling_diagnostic(repo, job, code)
        return
    current = repo.get_by_job_id(job_id) or job
    if settle_interruption(repo, job, result): return
    if result.status in {"UNKNOWN", "TIMED_OUT"}:
        if current.get("hermes_run_id"):
            _replace(repo, job_id, status="RECONCILING", stage="reconciling", error="模型结果未知；只读对账中，不会重新发送")
        else:
            _replace(repo, job_id, status="RECONCILING", stage="reconciling", error="模型接入结果未知；不会自动重新发送")
        return
    if result.status != "SUCCEEDED" or not result.payload:
        _finish(repo, job, "FAILED", "工作台命令未通过 Hermes 结构校验；没有执行业务修改。")
        return
    state = store if context["exam_id"] == "current" else store_for_exam(context["exam_id"])
    if context.get("spec_revision") is not None and context["spec_revision"] != state.get_spec_revision():
        _finish(repo, job, "CONFLICT", "命令解释期间试卷规格已变化，没有应用旧版本指令。")
        return
    current = _replace(repo, job_id, operation=result.payload["operation"],
        command_arguments_json=result.payload["arguments_json"], status="RUNNING", stage="executing") or job
    _execute_result(repo, current, context, result.payload)


def reconcile_workbench_message(job_id, *, repository=None, runtime=None):
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    if not job or job.get("job_kind") != "workbench_message" or job["status"] != "RECONCILING": return
    if job.get('control_interrupt'):
        from .control_reconcile import reconcile_interrupt
        return reconcile_interrupt(job['session_id'])
    if job.get('template_completion'):
        from .completion_worker import run_template_completion
        return run_template_completion(job_id, repository=repo, runtime=runtime, reconcile=True)
    if not job.get("hermes_run_id"):
        _replace(repo, job_id, reconcile_auto_poll=False, error="没有可查询的 Hermes run_id；保持待核对，不会重发")
        return
    workbench = WorkbenchRepository(repo).get(job["session_id"])
    user = next((item for item in workbench["messages"] if item["id"] == job["message_id"]), None)
    if not user: return
    if user.get("execution", {}).get("status") != "PENDING":
        _replace(repo, job_id, status="COMPLETED", stage="done", result_status=user["execution"]["status"])
        return
    agent = runtime or WorkbenchCommandRuntime()
    result = agent.reconcile(job, _context(repo, job), user["text"])
    if result.status == "UNKNOWN":
        attempts = int(job.get("reconcile_attempts", 0)) + 1
        delay = min(30, 2 ** min(attempts, 5))
        _replace(repo, job_id, reconcile_attempts=attempts,
            next_reconcile_at=(datetime.now(timezone.utc) + timedelta(seconds=delay)).isoformat())
        return
    if result.status != "SUCCEEDED" or not result.payload:
        _finish(repo, job, "FAILED", "已查询 Hermes 终态，但未得到有效命令；没有执行业务修改。")
        return
    current = _replace(repo, job_id, status="RUNNING", stage="executing",
        operation=result.payload["operation"], command_arguments_json=result.payload["arguments_json"]) or job
    _execute_result(repo, current, _context(repo, current), result.payload)


def reconcile_pending_workbench_messages(*, repository=None, limit=5):
    repo = repository or PostgresJobRepository()
    jobs = WorkbenchRepository(repo).reconciling_messages(limit)
    for job in jobs:
        reconcile_workbench_message(job["job_id"], repository=repo)
    return len(jobs)
