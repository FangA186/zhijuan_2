"""Crash-safe continuation and final artifact registration for authorized sessions."""
from __future__ import annotations

import copy
from uuid import NAMESPACE_URL, uuid5

from services.api.store import store_for_exam
from services.exam.blueprint_service import BlueprintService
from services.exam.job_service import GenerationJobService
from services.exam.planning_service import PlanningService
from services.api.planning_repository import PlanningRepository
from services.template_search.storage import TemplateFileStore
from services.template_search.repository import TemplateRepository
from services.template_search.service import TemplateService
from .generated_paper import render_generated_artifacts
from .reference_layout_renderer import LayoutRenderError
from .layout_admission import admit_generation, assistant_message as _assistant
from .progress import job_leaf_progress, question_leaf_count
from .student_workflow import mode_matches
from .repository import WorkbenchConflict, WorkbenchRepository
from .render_failure_projection import render_failure_task

def _planning(session, workflow, repo):
    exam_id, plan_id = session["exam_id"], workflow.get("plan_id")
    confirmed = workflow.get("confirmed_template")
    state = store_for_exam(exam_id)
    selected = TemplateService.get_current_selection(exam_id)
    template_id = (session.get("state") or {}).get("structure", {}).get("template_id")
    template = TemplateRepository().get_template(template_id) if template_id else None
    if (not workflow.get("authorization") or not confirmed or not selected or not template
            or confirmed.get("template_id") != template_id
            or any(selected.get(key) != confirmed.get(key) for key in
                ("template_id", "template_version", "structure_version", "confirmation_id"))
            or template.get("template_version") != confirmed.get("template_version")
            or state.get_spec_revision() != workflow.get("authorized_spec_revision")
            or not mode_matches(workflow, spec=state.get_canonical_spec())):
        workflow.pop("authorization", None)
        workflow.update(stage="blocked", summary="授权、规格或模板版本已变化；没有继续规划或生成。")
        repo.save_workflow(session["session_id"], session["version"], workflow,
            assistant_message=_assistant(session, "blocked", workflow["summary"], plan_id or "stale-plan"))
        return True
    job = PlanningRepository().get(f"planning:{exam_id}")
    if (not job or job.get("job_id") != plan_id or job.get("target_exam_id") != exam_id
            or job.get("spec_revision") != workflow.get("authorized_spec_revision")
            or not mode_matches(workflow, job=job)):
        workflow.pop("authorization", None)
        workflow.update(stage="blocked", summary="规划任务与当前授权规格不一致；没有继续出卷。")
        repo.save_workflow(session["session_id"], session["version"], workflow,
            assistant_message=_assistant(session, "blocked", workflow["summary"], plan_id or "stale-plan"))
        return True
    if job.get("status") in {"QUEUED", "RUNNING", "RECONCILING", "PAUSED"}:
        if job.get("status") == "RECONCILING":
            if workflow.get("stage") == "reconciling": return False
            workflow["stage"] = "reconciling"
            repo.save_workflow(session["session_id"], session["version"], workflow,
                task={"id": plan_id, "status": "RECONCILING", "stage": "planning", "progress": None})
            return True
        return False
    if job.get("status") != "COMPLETED":
        workflow.update(stage="failed", failure_reason="整卷规划未完成")
        workflow.pop("authorization", None)
        repo.save_workflow(session["session_id"], session["version"], workflow,
            assistant_message=_assistant(session, "failed", "规划未能完成；没有开始出卷。", plan_id))
        return True
    blueprint = state.get_blueprint()
    if blueprint.get("confirmed") is not True:
        BlueprintService.confirm_blueprint(blueprint.get("plan_id"), exam_id=exam_id,
            expected_revision=workflow["authorized_spec_revision"])
    generation = admit_generation(session, workflow, repo, exam_id, plan_id, _assistant)
    if not generation: return True
    workflow.update(stage="generating", generation_job_id=generation["job_id"], summary="规划完成，正在生成题目。")
    repo.save_workflow(session["session_id"], session["version"], workflow,
        task={"id": generation["job_id"], "status": generation["status"],
            "stage": "generation", "progress": 0},
        assistant_message=_assistant(session, "generating", "规划完成，正在生成题目。", generation["job_id"]))
    return True

def _render(session, workflow, repo):
    exam_id, job_id = session["exam_id"], workflow.get("generation_job_id")
    service_repo = GenerationJobService.repository()
    job = service_repo.get(exam_id)
    if not job or job.get("job_id") != job_id: return False
    if not mode_matches(workflow, job=job): raise ValueError("冻结出卷模式不一致")
    if job.get("status") in {"QUEUED", "RUNNING", "PAUSED", "RECONCILING", "CANCEL_REQUESTED", "CANCELLING"}:
        if job.get("status") == "RECONCILING":
            if workflow.get("stage") == "reconciling": return False
            workflow["stage"] = "reconciling"
            repo.save_workflow(session["session_id"], session["version"], workflow,
                task={"id": job_id, "status": "RECONCILING", "stage": "generation", "progress": None})
            return True
        if workflow.get("stage") == "reconciling" and job.get("status") in {"QUEUED", "RUNNING"}:
            workflow["stage"] = "generating"
            repo.save_workflow(session["session_id"], session["version"], workflow,
                task={"id": job_id, "status": job["status"], "stage": "generation", "progress": 0})
            return True
        return False
    if job.get("status") != "COMPLETED":
        workflow.update(stage="failed", failure_reason="有题目失败或未完成，未登记整卷文件")
        workflow.pop("authorization", None)
        repo.save_workflow(session["session_id"], session["version"], workflow,
            assistant_message=_assistant(session, "failed", "部分题目未完成，整卷文件没有登记；请在对话中查看失败说明。", job_id))
        return True
    confirmed = (job.get("spec_snapshot") or {}).get("confirmed_template") or {}
    selected = TemplateService.get_current_selection(exam_id)
    if (job.get("spec_revision") != workflow.get("authorized_spec_revision")
            or store_for_exam(exam_id).get_spec_revision() != workflow.get("authorized_spec_revision")
            or not selected or any(selected.get(key) != confirmed.get(key) for key in
                ("template_id", "template_version", "structure_version", "confirmation_id"))):
        workflow.pop("authorization", None)
        workflow.update(stage="blocked", summary="规格或模板版本已变化；没有登记过期整卷文件。")
        repo.save_workflow(session["session_id"], session["version"], workflow,
            assistant_message=_assistant(session, "blocked", workflow["summary"], job_id))
        return True
    workflow["stage"] = "rendering"
    rows = service_repo.results(job_id)
    from .student_workflow import render_context
    layout, source_docx = render_context(session, job, rows, confirmed)
    artifacts, fit_report = render_generated_artifacts(job, rows, layout,
        session["state"].get("structure"), source_docx=source_docx)
    template_id = job_id
    files_store = TemplateFileStore()
    registered = []
    for audience, name, media, data in artifacts:
        ext = "pdf" if media == "application/pdf" else "docx"
        from .generated_file_identity import generated_file_identity
        asset_id, content_sha = generated_file_identity(job_id, audience, ext, data)
        ref = files_store.save(template_id, name, data, media, asset_id=asset_id)
        url = f"/v1/exams/templates/{template_id}/assets/{asset_id}"
        registered.append({"id": asset_id, "kind": "generated", "name": name,
            "version": int(job.get("revision", 1)), "status": "READY", "media_type": media,
            "template_id": template_id, "job_id": job_id, "exam_id": exam_id,
            "session_id": session["session_id"], "audience": audience, "content_sha256": content_sha,
            "storage_key": ref["storage_key"], "download_url": url,
            "preview_url": url if media == "application/pdf" else None,
            "layout_review_required": fit_report.get("pagination_matches_source") is False})
    needs_review = sum(question_leaf_count(row["candidate"]["public"]) for row in rows
        if not isinstance(row.get("validation"), dict) or row["validation"].get("overall_status") != "PASS")
    workflow.update(stage="completed", file_job_id=job_id, render_fit_report=fit_report,
        requires_teacher_review=bool(needs_review) or fit_report.get("pagination_matches_source") is False,
        review_item_count=needs_review)
    workflow.pop("authorization", None)
    from .render_failure_summary import render_success_summary
    summary=render_success_summary(fit_report, needs_review,
        any(x[0] == "teacher_listening" for x in artifacts),
        workflow.get("generation_mode") == "student_only");workflow['summary']=summary
    workflow.pop('failure_reason', None);workflow.pop('failed_stage', None)
    task = {"id": job_id, "status": "COMPLETED", "stage": "completed", **job_leaf_progress(job),
        "completed_slots": job.get("completed_slots"), "total_slots": job.get("total_slots")}
    repo.save_workflow(session["session_id"], session["version"], workflow, task=task,
        files=registered, assistant_message=_assistant(session, "completed", summary, job_id))
    return True
def reconcile_workbench_generation(*, repository=None, limit=20):
    repo = repository or WorkbenchRepository()
    changed = 0
    for session_id in repo.pending_generation_workflows(limit):
        session = repo.get(session_id)
        if not session: continue
        workflow = session["state"].get("workflow") or {}
        baseline_workflow = copy.deepcopy(workflow)
        baseline_version = session["version"]
        try:
            if workflow.get("stage") == "planning":
                changed += bool(_planning(session, workflow, repo))
            elif workflow.get("stage") in {"generating", "rendering"}:
                changed += bool(_render(session, workflow, repo))
            elif workflow.get("stage") == "reconciling":
                if workflow.get("generation_job_id"):
                    changed += bool(_render(session, workflow, repo))
                elif workflow.get("plan_id"):
                    changed += bool(_planning(session, workflow, repo))
        except WorkbenchConflict:
            continue
        except Exception as exc:
            latest = repo.get(session_id)
            latest_workflow = (latest or {}).get("state", {}).get("workflow") or {}
            unchanged = (latest and latest.get("version") == baseline_version
                and latest_workflow == baseline_workflow)
            if unchanged:
                is_render = (baseline_workflow.get("stage") in {"rendering", "generating", "reconciling"}
                    and baseline_workflow.get("generation_job_id"))
                stage = "failed"
                summary = ("题目任务已结束，但本地文件生成失败；可以在对话中要求重新生成文件，任务不会重新调用模型。"
                    if is_render else "整卷规划未能继续；没有重发模型调用，原有状态可在对话中核对。")
                failed = dict(baseline_workflow, stage=stage, failed_stage="rendering" if is_render else "planning",
                    summary=summary, failure_reason=f"工作流步骤失败：{type(exc).__name__}")
                if isinstance(exc, LayoutRenderError):
                    from .render_failure_summary import layout_failure_summary
                    summary = layout_failure_summary(exc.fit_report)
                    failed.update(render_fit_report=exc.fit_report,
                        failure_reason="参考版式渲染未通过", summary=summary)
                failed.pop("authorization", None)
                try:
                    repo.save_workflow(session_id, baseline_version, failed,
                        task=render_failure_task(repo,baseline_workflow,exc) if is_render else None,
                        assistant_message=_assistant(latest, "failed", summary,
                            baseline_workflow.get("generation_job_id") or baseline_workflow.get("plan_id") or "workflow"))
                except WorkbenchConflict:
                    continue
                changed += 1
    return changed
