"""GET-only recovery for a persisted Hermes template-parser run."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .contracts import document_assets
from .jobs import ParseJobRepository
from .parse_mapping import compact_source_input, hydrate_mapping
from .repository import TemplateDocumentRepository
from .runtime import TemplateParserRuntime
from .validation import split_result
from .structure_reconciliation import _reconcile_structure

MAX_RECONCILE_WAIT_SECONDS = 5
RECONCILE_GRACE_SECONDS = 300


def _now():
    return datetime.now(timezone.utc)


def _mutate(jobs, job_id, **changes):
    job = jobs.get(job_id)
    if not job:
        return None
    if job.get('superseded_by') and set(changes) - {'usage_runs', 'usage_status',
            'semantic_proposal', 'semantic_rejected_proposal', 'semantic_rejected_error'}:
        return job
    version = job["version"]
    job.update(changes, version=version + 1, updated_at=_now().isoformat())
    try:
        return jobs.replace(job, version)
    except RuntimeError:
        return jobs.get(job_id)


def _record_usage(jobs, job_id, usage):
    from .usage_receipts import record_usage
    return record_usage(jobs, job_id, usage, _mutate)


def reconcile_template_parse_job(job_id, *, job_repository=None, runtime=None,
                                 timeout=MAX_RECONCILE_WAIT_SECONDS, force=True):
    if not 0 < timeout <= MAX_RECONCILE_WAIT_SECONDS:
        raise ValueError("reconciliation wait must be between 0 and 5 seconds")
    jobs = ParseJobRepository(job_repository)
    with jobs.psycopg.connect(jobs.dsn) as conn, conn.transaction():
        lock = conn.execute("SELECT pg_try_advisory_xact_lock(hashtextextended(%s, 0))",
            ("template-parse-reconcile:" + job_id,)).fetchone()[0]
        if not lock:
            return jobs.get(job_id)
        return _reconcile_locked(job_id, jobs, runtime, timeout, force)


def _reconcile_locked(job_id, jobs, runtime, timeout, force):
    job = jobs.get(job_id)
    if job and job.get('control_interrupt'):
        from services.workbench.control_reconcile import reconcile_interrupt
        reconcile_interrupt(job['workbench_session_id'])
        return jobs.get(job_id)
    if not job or job.get("job_kind") != "template_parse" or job["status"] != "RECONCILING":
        return job
    if job.get("native_bootstrap"):
        if not force: return job
        from services.workbench.native_binding_worker import run_native_binding
        return run_native_binding(job_id, repository=jobs.jobs, runtime=runtime, reconcile=True)
    if job.get("output_mode") == "structure_only":
        return _reconcile_structure(job, jobs, runtime, force)
    if not force and (job.get("reconcile_auto_poll") is False or
            job.get("next_reconcile_at") and datetime.fromisoformat(job["next_reconcile_at"]) > _now()):
        return job
    templates = TemplateDocumentRepository(jobs.jobs)
    snapshot = templates.get_source_snapshot(job["template_id"])
    bundle = templates.get_source_bundle(job["template_id"])
    source_revision = templates.get_source_revision(job["template_id"])
    if not snapshot or source_revision != job.get("source_revision"):
        return _finish_failure(jobs, job_id, "TEMPLATE_SOURCE_REVISION_CHANGED")
    if not bundle or not bundle.get("complete") or bundle.get("errors"):
        return _finish_failure(jobs, job_id, "TEMPLATE_SOURCE_BUNDLE_UNAVAILABLE")
    run_id = job.get("hermes_run_id")
    if not run_id:
        return _mutate(jobs, job_id, error_code="HERMES_RECONCILE_RUN_ID_MISSING",
            error="解析状态待对账；没有可查询的native run id", reconcile_auto_poll=False,
            next_reconcile_at=None)
    try:
        compact, aliases = compact_source_input(bundle["segments"], job["template_id"])
        runtime = runtime or TemplateParserRuntime()
        runtime.require_isolated_profile()
        index = int(job.get("hermes_chunk_index", 0))
        request = runtime.rebuild_reconcile_request(job, index, compact)
        result = runtime.reconcile_chunk(job_id, index, run_id, request=request, timeout=timeout,
                                         since=job.get("created_at"))
    except Exception:
        return _defer_unknown(jobs, job, "HERMES_RECONCILIATION_PENDING", force)
    _record_usage(jobs, job_id, result.usage)
    if result.status == "UNKNOWN":
        return _defer_unknown(jobs, jobs.get(job_id) or job, result.error_code, force)
    if result.status != "SUCCEEDED" or result.payload is None:
        current = jobs.get(job_id) or job
        terminal = "CANCELLED" if result.status == "CANCELLED" and current.get("stop_requested") else "FAILED"
        return _mutate(jobs, job_id, status=terminal, stage=terminal.lower(),
            error_code=result.error_code, error="Hermes解析未得到可确认结果；不会自动重发",
            reconcile_auto_poll=False, next_reconcile_at=None)
    return _save_reconciled_mapping(job, jobs, templates, bundle, result.payload, compact, aliases)



def _save_reconciled_mapping(job, jobs, templates, bundle, mapping, compact, aliases):
    try:
        payload = hydrate_mapping(mapping, bundle["segments"], aliases, bundle["assets"], job["template_id"])
        from .source_tables import coalesce_tables
        from .source_review import add_visual_review
        payload = add_visual_review(coalesce_tables(payload, bundle["segments"]), bundle["segments"])
        source_ids = {item["source_id"] for item in bundle["segments"]}
        asset_ids = {item["asset_id"] for item in bundle["assets"]}
        document, private = split_result(payload, source_ids, asset_ids, bundle["segments"])
        document["assets"] = document_assets(bundle["assets"])
    except Exception:
        return _finish_failure(jobs, job["job_id"], "TEMPLATE_PARSE_RESULT_INVALID")
    current = jobs.get(job["job_id"]) or job
    if current.get("stop_requested"):
        templates.save_parse_proposal(job["job_id"], job["template_id"], job["source_revision"],
                                      job["base_draft_version"], document, private)
        return jobs.get(job["job_id"])
    version = templates.save_parsed_if_current(job["job_id"], job["template_id"],
        job["base_draft_version"], document, private)
    if version is None:
        templates.save_parse_proposal(job["job_id"], job["template_id"], job["source_revision"],
                                      job["base_draft_version"], document, private)
    return jobs.get(job["job_id"])


def _finish_failure(jobs, job_id, error_code):
    current = jobs.get(job_id)
    if current and current.get("superseded_by"):
        return current
    job = _mutate(jobs, job_id, status="FAILED", stage="failed", error_code=error_code,
        error="隔离原件或解析结果未通过可信校验", reconcile_auto_poll=False, next_reconcile_at=None)
    if job and job.get("superseded_by"):
        return job
    if job and job.get("workbench_session_id"):
        from services.workbench.repository import WorkbenchRepository
        WorkbenchRepository(jobs.jobs).fail_task(job["workbench_session_id"], "FAILED", job["error"],
            message_id=job.get("workbench_message_id"), expected_task_id=job_id)
    return job


def _defer_unknown(jobs, job, error_code, force):
    now = _now()
    deadline = job.get("reconcile_deadline_utc")
    if not deadline:
        try:
            deadline = (datetime.fromisoformat(job["deadline_utc"]) +
                timedelta(seconds=RECONCILE_GRACE_SECONDS)).isoformat()
        except (KeyError, ValueError):
            deadline = (now + timedelta(seconds=RECONCILE_GRACE_SECONDS)).isoformat()
    automatic = job.get("reconcile_auto_poll", True) and now < datetime.fromisoformat(deadline)
    attempts = int(job.get("reconcile_attempts", 0)) + 1
    delay = min(30, 2 ** min(attempts, 5))
    next_poll = (now + timedelta(seconds=delay)).isoformat() if automatic else None
    return _mutate(jobs, job["job_id"], status="RECONCILING", stage="reconciling",
        error_code=error_code or "HERMES_RECONCILIATION_PENDING",
        error="解析运行状态仍待对账；不会自动重发", reconcile_attempts=attempts,
        reconcile_deadline_utc=deadline, reconcile_auto_poll=automatic,
        next_reconcile_at=next_poll, last_reconciled_at=now.isoformat())


def reconcile_pending_template_parse_jobs(*, limit=1, timeout=MAX_RECONCILE_WAIT_SECONDS):
    jobs = ParseJobRepository()
    count = 0
    for job in jobs.reconciling_for_poll(limit):
        if job.get("hermes_run_id"):
            reconcile_template_parse_job(job["job_id"], job_repository=jobs.jobs,
                timeout=timeout, force=False)
            count += 1
    return count
