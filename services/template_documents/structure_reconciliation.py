"""GET-only structure recovery, separate from document mapping recovery."""
from datetime import datetime

from .repository import TemplateDocumentRepository


def _reconcile_structure(job, jobs, runtime, force):
    from .reconciliation import _now, _mutate, _defer_unknown, _record_usage, _finish_failure
    if job.get("superseded_by"):
        return _reconcile_abandoned_cost(job, jobs, runtime) if force else job
    next_poll = job.get("next_reconcile_at")
    if not force and (job.get("reconcile_auto_poll") is False or
            next_poll and datetime.fromisoformat(next_poll) > _now()):
        return job
    from services.workbench.structure_runtime import TemplateStructureRuntime
    from services.workbench.structure_worker import _save
    templates = TemplateDocumentRepository(jobs.jobs)
    bundle = templates.get_source_bundle(job["template_id"])
    if not bundle or not bundle.get("complete") or bundle.get("errors"):
        return _finish_failure(jobs, job["job_id"], "TEMPLATE_SOURCE_BUNDLE_UNAVAILABLE")
    if not job.get("hermes_run_id"):
        return _mutate(jobs, job["job_id"], status="RECONCILING", stage="reconciling",
            error_code="HERMES_RECONCILE_RUN_ID_MISSING", error="解析结果未知；没有可查询的run_id，不会再次调用模型",
            reconcile_auto_poll=False, next_reconcile_at=None)
    try:
        if job.get('semantic_rebind'):
            from services.workbench.semantic_rebind_runtime import TemplateSemanticRebindRuntime
            runtime = runtime or TemplateSemanticRebindRuntime()
        agent = runtime or TemplateStructureRuntime()
        agent.require_isolated_profile()
        result = agent.reconcile(job, bundle, job.get("hermes_run_id", ""))
    except Exception:
        return _defer_unknown(jobs, job, "HERMES_RECONCILIATION_PENDING", force)
    _record_usage(jobs, job["job_id"], result.usage)
    latest = jobs.get(job["job_id"]) or job
    if latest.get("superseded_by"):
        return latest
    if result.status == "UNKNOWN":
        from services.workbench.semantic_terminal import closeout_semantic_failure
        closed = closeout_semantic_failure(jobs.get(job['job_id']) or job, jobs, bundle, agent, force=force)
        if closed is not None:
            return closed
        return _defer_unknown(jobs, jobs.get(job["job_id"]) or job, result.error_code, force)
    if job.get('semantic_rebind') and result.status == 'FAILED' and isinstance(result.payload, dict):
        _mutate(jobs, job['job_id'], semantic_rejected_proposal=result.payload,
                semantic_rejected_error=result.error_code)
    from services.workbench.structure_binding_stage import recover_structure_payload
    # reconcile() decodes output only after checking the exact completed run.
    recovered = recover_structure_payload(result, {'hermes_native_status': 'completed'}, job)
    if (result.status != "SUCCEEDED" or result.payload is None) and recovered is None:
        return _finish_failure(jobs, job["job_id"], result.error_code or "HERMES_STRUCTURE_PARSE_FAILED")
    try:
        from services.workbench.structure_feedback import StructureFeedback
        feedback = StructureFeedback.resume(job, lambda changes: _mutate(jobs, job["job_id"],
            stage=changes["feedback"]["events"][-1]["stage"], **changes))
        _save(job, jobs, bundle, result.payload, feedback=feedback)
        feedback.stage("done")
    except Exception:
        return _finish_failure(jobs, job["job_id"], "TEMPLATE_STRUCTURE_RESULT_INVALID")
    return jobs.get(job["job_id"])



def _reconcile_abandoned_cost(job, jobs, runtime):
    """Explicit GET-only accounting continues without touching current session/business."""
    from .reconciliation import _record_usage
    try:
        bundle = TemplateDocumentRepository(jobs.jobs).get_source_bundle(job['template_id'])
        if not bundle or not bundle.get('complete') or bundle.get('errors'):
            return job
        from services.workbench.semantic_rebind_runtime import TemplateSemanticRebindRuntime
        agent = runtime or TemplateSemanticRebindRuntime()
        agent.require_isolated_profile()
        result = agent.reconcile(job, bundle, job['hermes_run_id'])
        _record_usage(jobs, job['job_id'], result.usage)
    except Exception:
        return jobs.get(job['job_id']) or job
    return jobs.get(job['job_id']) or job
