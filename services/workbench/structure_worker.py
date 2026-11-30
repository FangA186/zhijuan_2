"""Worker entry point for one-call structure parsing and GET-only reconciliation."""
from __future__ import annotations

from datetime import datetime, timezone

from services.template_documents.jobs import ParseJobRepository
from .structure_deadline import phase_deadline, LocalAdmissionExpired, LOCAL_EXPIRY
from services.template_documents.repository import TemplateDocumentRepository
from services.template_documents.worker import _prepare_bundle
from .blank_template import try_store_blank_files
from .repository import WorkbenchRepository
from .structure_runtime import TemplateStructureRuntime
from .structure_feedback import StructureFeedback, validated_summary
from .structures import validate_structure


def _safe_hermes_error_code(value):
    from .structure_error_codes import safe_structure_error
    return safe_structure_error({'error_code': value}) or "HERMES_RESULT_UNCONFIRMED"


def preprocess_error(bundle):
    """Keep the trusted preprocessing reason visible instead of a generic failure.

    The page shows ``task.error`` verbatim, so a linked-image or oversize DOCX
    must say what the teacher has to fix rather than only "preprocessing failed".
    """
    reasons = [str(item.get("message")) for item in (bundle.get("errors") or [])
               if isinstance(item, dict) and item.get("message")]
    base = "原件隔离预处理未能确认完整性；未调用模型"
    return base + ("：" + reasons[0] if reasons else "")


def _update(jobs, job_id, **changes):
    current = jobs.get(job_id)
    if not current: return None
    if current.get('superseded_by') and set(changes) - {'usage_runs', 'usage_status',
            'semantic_proposal', 'semantic_rejected_proposal', 'semantic_rejected_error'}:
        return current
    expected = current["version"]
    current.update(changes, version=expected + 1, updated_at=datetime.now(timezone.utc).isoformat())
    try: return jobs.replace(current, expected)
    except RuntimeError: return jobs.get(job_id)


def _save(job, jobs, bundle, structure, feedback=None):
    if job.get('semantic_rebind'):
        from .semantic_rebind import save_semantic_result
        return save_semantic_result(job, jobs, bundle, structure)
    from .structure_binding_stage import prepare_structure_stages
    original_structure = structure
    structure, native, capability, binding_stage = prepare_structure_stages(job, bundle, structure)
    if job.get('repair_attempt'):
        templates = TemplateDocumentRepository(jobs.jobs)
        if templates.get_source_revision(job['template_id']) != job['source_revision']:
            raise ValueError('修复期间原件版本已变化，结果未保存')
        current = WorkbenchRepository(jobs.jobs).get(job['workbench_session_id'])
        if (not current or current['version'] != job['workbench_session_version']
                or (current.get('state', {}).get('task') or {}).get('id') != job['job_id']):
            raise ValueError('修复期间会话任务已变化，结果未保存')
        from .structure_repair_runtime import guard_repair_result
        guard_repair_result(job, bundle, original_structure)
    if feedback:
        feedback.stage("validating", counts=validated_summary(structure))
    if structure.get("template_id") != job["template_id"] or structure.get("version") != 1:
        raise ValueError("结构版本与上传原件不一致")
    pages = {page["page"] for page in bundle.get("pages", [])}
    def check(item):
        if set(item.get("source_pages", [])) - pages: raise ValueError("结构引用了不存在的原卷页码")
        for child in item.get("children", []): check(child)
    for section in structure["sections"]:
        for question in section["questions"]: check(question)
    for group in structure.get("material_groups", []): check(group)
    if feedback:
        feedback.stage("rendering")
    from .template_binding import save_structure_version
    bundle = TemplateDocumentRepository(jobs.jobs).get_source_bundle(job["template_id"])
    save_structure_version(job["template_id"], structure, bundle or {})
    repo = WorkbenchRepository(jobs.jobs)
    session = repo.get(job["workbench_session_id"])
    layout = (session or {}).get("state", {}).get("reference_layout") or (bundle or {}).get("reference_layout")
    refs, fit_report = try_store_blank_files(structure, layout,
        preview=bool(layout and layout.get("status") != "LOCKED"), source_bundle=bundle)
    if not repo.save_structure(job["workbench_session_id"], job["workbench_session_version"], structure,
                               [{"template_id": job["template_id"], "asset": ref, "kind": ref["kind"]} for ref in refs],
                               render_fit_report=fit_report, native_template=native,
                               binding_stage=binding_stage,
                               message_id=job.get("workbench_message_id")):
        raise ValueError("工作会话不存在，结构未保存")
    saved = _update(jobs, job["job_id"], status="COMPLETED", stage="done", output_structure=structure,
                    output_draft_version=1, render_fit_report=fit_report, error=None, error_code=None,
                    binding_stage=binding_stage,
                    **({"native_parser_capability": capability} if capability else {}))
    return saved


def run_structure_parse_job(job_id, *, repository=None, runtime=None):
    jobs = ParseJobRepository(repository)
    job = jobs.get(job_id)
    if not job or job.get("output_mode") != "structure_only" or job["status"] != "QUEUED": return
    job = _update(jobs, job_id, status="RUNNING", stage="preprocessing", started_at=job.get("started_at") or datetime.now(timezone.utc).isoformat())
    feedback = StructureFeedback(job, lambda changes: _update(jobs, job_id,
        stage=changes["feedback"]["events"][-1]["stage"], **changes))
    templates = TemplateDocumentRepository(jobs.jobs)
    snapshot = templates.get_source_snapshot(job["template_id"])
    failure_code = None
    try:
        if not job.get("semantic_rebind"):
            original_deadline = job["deadline_utc"]
            job = _update(jobs, job_id, deadline_utc=phase_deadline(job),
                          original_deadline_utc=original_deadline)
        if not snapshot: raise ValueError("上传原件不存在")
        if job.get("repair_attempt"):
            session = WorkbenchRepository(jobs.jobs).get(job["workbench_session_id"])
            if not session or (session.get("state", {}).get("task") or {}).get("id") != job_id:
                raise ValueError("修复任务不再是当前任务；未调用模型")
        if job.get("repair_attempt") and templates.get_source_revision(job["template_id"]) != job["source_revision"]:
            raise ValueError("修复原件版本已变化；未调用模型")
        bundle = templates.get_source_bundle(job["template_id"]) or _prepare_bundle(templates, snapshot, job)
        if not bundle.get("complete") or bundle.get("errors"):
            from .structure_failure import SOURCE_ERRORS, MINERU_ERRORS
            failure_code = next((e['code'] for e in bundle.get('errors') or []
                if isinstance(e, dict) and e.get('code') in (SOURCE_ERRORS | MINERU_ERRORS)), None)
            raise ValueError(preprocess_error(bundle))
        if job.get('semantic_rebind'):
            from .semantic_rebind import validate_semantic_job
            validate_semantic_job(job, jobs, bundle)
        feedback.stage("parsing", source_pages=len(bundle.get("pages", [])))
        if job.get('semantic_rebind'):
            from .semantic_rebind_runtime import TemplateSemanticRebindRuntime
            runtime = runtime or TemplateSemanticRebindRuntime()
        agent = runtime or TemplateStructureRuntime()
        from .control_fence import settle_interruption
        if settle_interruption(jobs.jobs, job): return
        agent.require_isolated_profile()
        job = _update(jobs, job_id, stage="parsing", planned_calls=1)
        def emit(event):
            if event.get("task_ref") != f"workbench-structure-{job_id}":
                return
            if event.get("event") == "hermes_run_admitted":
                current = jobs.get(job_id) or {}
                run_id = event.get("run_id")
                if feedback.admitted(run_id):
                    _update(jobs, job_id, hermes_run_id=run_id,
                            run_ids=[*current.get("run_ids", []), run_id])
            elif event.get("event") == "hermes_run_completed":
                current = jobs.get(job_id) or {}
                changes = {"hermes_output_valid": event.get("output_valid") is True,
                           "hermes_native_status": event.get("native_status")}
                _update(jobs, job_id, **changes)
            elif event.get("event") == "activity":
                feedback.activity(event)
        result = agent.parse(job, bundle, emit, lambda: bool((jobs.get(job_id) or {}).get("stop_requested")))
        observed = jobs.get(job_id) or job
        if settle_interruption(jobs.jobs, job, result): return
        if result.status in {"UNKNOWN", "TIMED_OUT"} and observed.get("hermes_run_id"):
            result = agent.reconcile(job, bundle, observed["hermes_run_id"])
        if result.usage and not (jobs.get(job_id) or {}).get("usage_runs"):
            if result.usage.get("source") in {"budget_proxy", "dsh_events"}:
                current = jobs.get(job_id) or {}
                _update(jobs, job_id, usage_runs=[*current.get("usage_runs", []), dict(result.usage)],
                        usage_status="reported")
        if result.status == "UNKNOWN":
            failure_code = _safe_hermes_error_code(result.error_code)
            feedback.stage("reconciling")
            _update(jobs, job_id, status="RECONCILING", stage="reconciling",
                    error="解析结果未知；保留原件并等待只读对账，不会重新调用模型",
                    error_code=failure_code)
            return
        if job.get('semantic_rebind') and result.status == 'FAILED' and isinstance(result.payload, dict):
            _update(jobs, job_id, semantic_rejected_proposal=result.payload,
                    semantic_rejected_error=_safe_hermes_error_code(result.error_code))
        from .mineru_outline import finish_layout_outline
        if finish_layout_outline(jobs, jobs.get(job_id) or job, bundle, result): return
        from .structure_binding_stage import recover_structure_payload
        recovered = recover_structure_payload(result, jobs.get(job_id) or {}, job)
        if (result.status != "SUCCEEDED" or result.payload is None) and recovered is None:
            error_code = _safe_hermes_error_code(result.error_code)
            failure_code = error_code
            raise ValueError(f"Hermes 未返回可确认的 TemplateStructureV1 ({error_code})；原件已保留")
        latest = jobs.get(job_id) or {}
        if latest.get("stop_requested") or latest.get("status") != "RUNNING":
            _update(jobs, job_id, status="CANCELLED", stage="cancelled", error="解析已取消，未保存结构")
            if job.get("workbench_session_id"):
                WorkbenchRepository(jobs.jobs).fail_task(job["workbench_session_id"], "CANCELLED",
                    "解析已取消，未保存结构", message_id=job.get("workbench_message_id"))
            return
        _save(job, jobs, bundle, result.payload, feedback=feedback)
        feedback.stage("done")
    except Exception as exc:
        if isinstance(exc, LocalAdmissionExpired): failure_code = LOCAL_EXPIRY
        current = jobs.get(job_id) or job
        uncertain = current.get("hermes_run_id") and current["status"] == "RUNNING" and current.get("hermes_output_valid") is None
        state = "RECONCILING" if uncertain else "FAILED"
        feedback.stage("reconciling" if uncertain else "failed")
        _update(jobs, job_id, status=state, stage=state.lower(), error=str(exc)[:500],
                error_code=failure_code)
        if state == "FAILED" and job.get("workbench_session_id"):
            WorkbenchRepository(jobs.jobs).fail_task(job["workbench_session_id"], state,
                str(exc)[:500], message_id=job.get("workbench_message_id"))
