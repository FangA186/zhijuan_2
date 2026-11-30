"""Durable worker execution for one bounded Hermes template-search run."""
from __future__ import annotations

import time
from datetime import datetime, timezone

from .hermes_runtime import HermesTemplateSearchRuntime
from .job_repository import TemplateSearchJobRepository
from .repository import TemplateRepository
from .worker_activity import _mutate, _record_event
from services.api.repositories import PostgresJobRepository


def run_search_job(job_id: str, *, repository: PostgresJobRepository | None = None,
                   runtime: HermesTemplateSearchRuntime | None = None) -> None:
    jobs = TemplateSearchJobRepository(jobs=repository or PostgresJobRepository())
    from .policy import SEARCH_ENABLED
    if not SEARCH_ENABLED:
        job = jobs.get(job_id)
        if job and job.get('status') == 'QUEUED':
            if job.get('hermes_run_id') or any(c['status'] in {'STARTED', 'UNKNOWN'} for c in jobs.calls(job_id)):
                job.update(status='RECONCILING', stop_requested=True,
                           error='检索已关闭；旧外部调用待对账，不会重发。')
                jobs.replace(job, job['version'])
            else:
                jobs.cancel(job_id)
        return
    templates = TemplateRepository(jobs=jobs.jobs)
    agent = runtime or HermesTemplateSearchRuntime()
    job = jobs.get(job_id)
    if not job or job.get("status") != "QUEUED":
        return
    job = jobs.claim(job_id)
    if not job:
        return
    if _remaining(job) <= 0:
        _settle(jobs, job_id, "FAILED", "搜索任务排队超时，没有发出模型请求", agent=agent)
        return

    def cancelled():
        current = jobs.get(job_id)
        return not current or current.get("status") != "RUNNING" or current.get("stop_requested")

    if cancelled():
        _settle(jobs, job_id, "CANCELLED", "检索在Hermes admission前停止", agent=agent)
        return
    try:
        agent.require_isolated_profile()
        result = agent.run(jobs.get(job_id), lambda event: _record_event(jobs, job_id, event), cancelled)
    except Exception:
        current = jobs.get(job_id)
        if current and (current.get("hermes_run_id") or current.get("stop_requested")):
            jobs.seal(job_id, "RUNTIME_EXCEPTION")
        current, calls = jobs.get(job_id), jobs.calls(job_id)
        pending = any(call["status"] in {"STARTED", "UNKNOWN"} for call in calls)
        if pending or current and current.get("hermes_run_id"):
            jobs.seal(job_id, "RUNTIME_EXCEPTION")
        else:
            _settle(jobs, job_id, "FAILED", "检索运行环境不可用", agent=agent)
        return
    jobs.seal(job_id, f"HERMES_{result.status}")
    _record_run_result(jobs, job_id, result)
    current = jobs.get(job_id)
    calls = jobs.calls(job_id)
    if not current:
        return
    if result.status == "UNKNOWN":
        if current.get("stop_requested"):
            _stop_and_reconcile(jobs, agent, current, calls)
        else:
            jobs.seal(job_id, "EXTERNAL_RESULT_UNKNOWN")
            _mutate(jobs, job_id, lambda item: item.update(error="外部调用结果未知；不会自动重发"))
        return
    if result.status == "CANCELLED" or current.get("stop_requested"):
        no_external_run = result.status == "CANCELLED" and result.error_code == "TASK_CANCELLED_BEFORE_START"
        _stop_and_reconcile(jobs, agent, current, calls, no_external_run=no_external_run)
        return
    if result.status != "SUCCEEDED":
        _settle(jobs, job_id, "FAILED", "Hermes 模板检索未完成", agent=agent)
        return
    result_status = "CANCELLED" if current.get("stop_requested") else "COMPLETED"
    error = None if result_status == "CANCELLED" or templates.search_candidates(job_id) else "未找到地区可核对且完整可预览的原卷"
    _settle(jobs, job_id, result_status, error, agent=agent)


def _stop_and_reconcile(jobs, agent, job, calls, *, no_external_run=False):
    jobs.seal(job["job_id"], "STOP_OR_RECONCILE")
    run_id = job.get("hermes_run_id")
    if no_external_run and not run_id and not any(call["status"] in {"STARTED", "UNKNOWN"} for call in calls):
        _settle(jobs, job["job_id"], "CANCELLED", "检索在Hermes admission前停止", agent=agent)
        return
    if run_id:
        agent.stop_job(job["job_id"], run_id)
        deadline = time.monotonic() + min(15, max(1, _remaining(job) + 5))
        while time.monotonic() < deadline:
            state = agent.get_run(job["job_id"], run_id)
            if state and state.get("status") in {"completed", "failed", "cancelled", "interrupted"}:
                _record_terminal_run_state(jobs, job["job_id"], state)
                failed_search = any(call["status"] == "FAILED" and call["kind"] == "search" for call in jobs.calls(job["job_id"]))
                final = "FAILED" if failed_search else "CANCELLED"
                error = "DeepSeek 搜索工具返回已知失败" if failed_search else "检索已停止；已取得的候选仍可预览"
                _settle(jobs, job["job_id"], final, error, agent=agent)
                return
            time.sleep(.25)
    _finish(jobs, job["job_id"], "RECONCILING", "Hermes 停止状态未知；不会释放检索任务锁")


def _record_run_result(jobs, job_id, result) -> None:
    usage = dict(result.usage) if result.usage else {}

    def update(job):
        job["hermes_status"] = result.status
        job["usage_status"] = "reported" if usage else "unknown"
        if usage:
            previous = job.get("usage")
            merged = dict(previous) if isinstance(previous, dict) else {}
            merged["hermes"] = usage
            job["usage"] = merged
        if result.error_code:
            job["error_code"] = result.error_code

    _mutate(jobs, job_id, update)


def _record_terminal_run_state(jobs, job_id, state):
    usage = state.get("usage")

    def update(job):
        job["hermes_reconciled_status"] = state["status"]
        if isinstance(usage, dict) and usage:
            previous = job.get("usage")
            merged = dict(previous) if isinstance(previous, dict) else {}
            merged["hermes"] = usage
            job["usage"] = merged
            job["usage_status"] = "reported"
        if not job.get("error_code") and isinstance(state.get("error_code"), str) and state["error_code"]:
            job["error_code"] = state["error_code"]

    _mutate(jobs, job_id, update)


def _finish(jobs, job_id, status, error):
    current = jobs.get(job_id)
    if not current or current["status"] in {"COMPLETED", "FAILED", "CANCELLED"}:
        return current
    return _mutate(jobs, job_id, lambda job: job.update(status=status, error=error, updated_at=_now()))


def _settle(jobs, job_id, status, error, *, agent, usage=None):
    current = jobs.seal(job_id, status)
    if not current:
        return
    deadline = time.monotonic() + 2
    calls = jobs.calls(job_id)
    while any(call["status"] == "STARTED" for call in calls) and time.monotonic() < deadline:
        time.sleep(.1)
        calls = jobs.calls(job_id)
    if any(call["status"] in {"STARTED", "UNKNOWN"} for call in calls):
        _mutate(jobs, job_id, lambda job: job.update(error="搜索工具调用尚未核对；任务保留在RECONCILING"))
        return
    if any(call["kind"] == "search" and call["status"] == "FAILED" for call in calls):
        status, error = "FAILED", "DeepSeek 搜索工具返回已知失败；不会自动切换提供商"
    def update(job):
        job.update(status=status, error=error, updated_at=_now())
        if usage is not None:
            job["usage"] = usage
    _mutate(jobs, job_id, update)
    if agent:
        agent.release(job_id)


def _remaining(job):
    return (datetime.fromisoformat(job["deadline_utc"].replace("Z", "+00:00"))
            - datetime.now(timezone.utc)).total_seconds()


def _now():
    return datetime.now(timezone.utc).isoformat()
