"""Build the read-only teacher projection for one workbench session."""
from fastapi import HTTPException
import copy

from services.api.repositories import PostgresJobRepository
from services.exam.spec_service import SpecService
from services.workbench.capabilities import generation_capability
from services.workbench.repository import WorkbenchRepository
from services.workbench.structure_feedback import project_template_task
from .snapshot_feedback import _stage_for_kind, _safe_task_error, _safe_job_feedback
from .generation_display import generation_display_fields
from .native_file_retry import file_retry_fields
from .generation_shape_targets import shape_repair_fields
from .completion_projection import project_completion_task, completion_workflow
from .native_projection import native_layout_projection
from .snapshot_files import _files
from .layout_projection import reference_layout_projection as _reference_layout_projection

def snapshot(session_id: str):
    repo = WorkbenchRepository()
    data = repo.get(session_id)
    if not data: raise HTTPException(404, "工作会话不存在")
    spec = SpecService.get_spec(data["exam_id"])
    task = data["state"].get("task")
    task_job = None
    workflow_state = data['state'].get('workflow') or {}
    if not task and workflow_state.get('stage') in {'generating', 'reconciling'} and workflow_state.get('generation_job_id'):
        task_job = PostgresJobRepository().get_by_job_id(workflow_state['generation_job_id'])
        if task_job and task_job.get('exam_id') == data['exam_id']:
            task = {'id': workflow_state['generation_job_id'], 'stage': 'generation'}
        else:
            task_job = None
    if task and task.get("id"):
        job = task_job or PostgresJobRepository().get_by_job_id(task["id"])
        task_job = job
        parsed = project_template_task(job, task["id"]) if job else None
        prepared = project_completion_task(job, data, task["id"]) if job else None
        if prepared: task = prepared
        elif parsed and job.get("workbench_session_id") == data["session_id"]:
            task = parsed
        elif job and job.get('job_kind')=='draft_style_advice':
            from services.draft_first.setup_state import style_task
            task=style_task(job)
        elif job and job.get("job_kind") != "template_parse":
            from .progress import job_leaf_progress, generation_diagnostics
            leaf_progress = job_leaf_progress(job)
            stage = job.get("stage") or task.get("stage") or _stage_for_kind(job.get("job_kind"))
            feedback = _safe_job_feedback(job, leaf_progress, stage)
            task = {"id": task["id"], "kind": job.get("job_kind"), "created_at": job.get("created_at"), "status": job.get("status") or task.get("status"), "stage": stage,
                **leaf_progress, "completed_slots": job.get("completed_slots"), "total_slots": job.get("total_slots"),
                "version": job.get("version"), "updated_at": job.get("updated_at"),
                "error": _safe_task_error(job.get("status")), "feedback": feedback,
                **generation_diagnostics(job)}
    elif data["exam_id"] == "current":
        from services.exam.job_service import GenerationJobService
        job = GenerationJobService.get_current_job("current")
        task_job = job
        if job and job.get("job_kind") != "template_parse": task = {
            "id": job.get("job_id", ""), "status": job.get("status", "FAILED"),
            "stage": job.get("stage", "unknown"), "progress": job.get("progress"),
            "error": _safe_task_error(job.get("status"))}
    from .structure_repair import repair_eligibility
    structure_repair = None
    if task_job and task_job.get("workbench_session_id") == data["session_id"]:
        structure_repair = repair_eligibility(task_job)
        latest_original = next((file for file in reversed(data["files"])
            if file.get("kind") == "original"), None)
        if (not latest_original or latest_original.get("template_id") != task_job.get("template_id")
                or not task or task.get("id") != structure_repair.get("parent_job_id")):
            structure_repair = {**structure_repair, "eligible": False, "reason": "当前原卷或任务已变化，请重新读取。"}
    files = _files(data, task_job)
    undo = repo.undoable(data["session_id"])
    can_generate, reason = generation_capability(data["exam_id"], data["state"])
    workflow = _workflow_projection(data["state"].get("workflow"), data["state"])
    reference_layout = _reference_layout_projection(data["state"].get("reference_layout"))
    from .pdf_component_projection import pdf_component_projection
    reference_layout = pdf_component_projection(data['state']) or reference_layout
    if (reference_layout and reference_layout.get("status") == "LOCKED"
            and reference_layout.get("structure_version") != (data["state"].get("structure") or {}).get("version")):
        reference_layout["status"] = "STALE"
    if reference_layout and task_job and task_job.get("status") == "COMPLETED":
        slots = (task_job.get("plan_snapshot") or {}).get("slots") or task_job.get("slots") or []
        leaves, groups = [], []
        def visit(rows):
            for slot in rows:
                if not isinstance(slot, dict): continue
                if slot.get("material_group_id"):
                    groups.append(slot["material_group_id"])
                children = slot.get("child_slots") or []
                if children: visit(children)
                elif slot.get("template_slot_id"):
                    leaves.append({"id": slot["template_slot_id"], "label":
                        f"{slot.get('order', '')} · {slot.get('question_type', '题目')}"})
        visit(slots)
        reference_layout["available_slots"] = leaves
        reference_layout["available_groups"] = [{"id": group, "label": group} for group in dict.fromkeys(groups)]
        from .layout_binding_suggestions import suggestions
        reference_layout["binding_suggestions"] = suggestions(reference_layout,
            data["state"].get("structure"), task_job)
    if workflow and workflow.get("stage") == "generating" and task_job and task_job.get("status") == "COMPLETED":
        workflow["stage"] = "rendering"
        workflow["summary"] = "题目已完成，正在从已保存结果生成下载文件。"
    from .semantic_retry_projection import semantic_retry_projection
    semantic_retry = semantic_retry_projection(data, task_job, jobs=repo.jobs)
    from .generation_retry import generation_retry_projection
    generation_retry = generation_retry_projection(data, task_job, repository=repo.jobs)
    from .completion_retry import completion_retry_eligibility
    from services.workbench.guidance import derive_session_guidance
    workflow = completion_workflow(workflow, task)
    guidance = derive_session_guidance(data, spec, task, workflow)
    from .execution_runtime import execution_runtime, runtime_guidance
    runtime = execution_runtime()
    guidance = runtime_guidance(task, guidance, runtime)
    from .processing_stages import processing_stages, stage_guidance
    stages = processing_stages(data['state'], task_job, runtime)
    guidance = stage_guidance(guidance, stages, task_job)
    from .native_binding_projection import binding_actions
    binding = binding_actions(data, task_job, repo.jobs)
    shape_fields = shape_repair_fields(task_job, data["state"], repo.jobs)
    bad_slots = (shape_fields.get('generation_shape_repair') or {}).get('slot_ids', [])
    if bad_slots:
        for file in files:
            if file.get('kind') == 'generated':
                file['status'] = 'STALE'; file['current_native_draft'] = False
    from .control_policy import revised_messages, controls
    control = controls(data, [task_job] if task_job else [])
    if workflow and workflow.get('stage') == 'interrupted' and not control['pending']:
        workflow['summary'] = '任务已中断；原要求、文件和已完成内容保留。'
        task = {**(task or {}), 'status': 'CANCELLED', 'stage': 'cancelled'}
    if workflow and workflow.get('stage') == 'interrupted':
        guidance['status_label'] = '正在确认中断' if control['pending'] else '任务已中断'
    from services.requirements.projection import projection as requirements_projection, planning_repair_projection
    from services.listening_tts.projection import project as listening_audio_projection
    listening_audio = listening_audio_projection(data["state"], jobs=repo.jobs)
    from services.material_understanding.sources import projection as understanding_projection
    understanding = understanding_projection(data)
    if understanding and task_job and task_job.get('job_id') == understanding.get('id'):
        understanding['status'] = task_job['status']
    if task and task_job and task_job.get('public_error'):
        task = {**task, 'public_error': task_job['public_error'], 'error': task_job['public_error']['message']}
        if understanding and understanding.get('id') == task.get('id'):
            understanding['error'] = task_job['public_error']
    return {"material_understanding": understanding, "workflow_mode": data["state"].get("workflow_mode", "legacy_scored_v1"), "draft_first": data["state"].get("draft_first"), "curriculum_selection_initialized": "curriculum_selection" in data["state"], "curriculum_selection": data["state"].get("curriculum_selection"), "planning_repair": planning_repair_projection(task_job), "requirements_interpretation": requirements_projection(data, repo.jobs), "processing_stages": stages, "session_id": data["session_id"], "exam_id": data["exam_id"], "title": data["title"],
        "version": data["version"], "updated_at": data["updated_at"], "spec": spec,
        "answer_sheet_template": __import__('services.draft_first.answer_template_upload', fromlist=['public_answer_template']).public_answer_template(data['state'].get('answer_sheet_template'), data['session_id']),
        "mineru_outline": data["state"].get("mineru_outline"), "structure": data["state"].get("structure"), "workflow": workflow, "guidance": guidance,
        "reference_layout": reference_layout, "structure_repair": structure_repair, "semantic_retry": semantic_retry,
        "generation_retry": generation_retry, "completion_retry": (completion_retry_eligibility(task_job, data)
            if task_job and isinstance(task_job.get('template_completion'), dict) else None), **binding, **generation_display_fields(task_job, repo.jobs, data["state"].get("native_template"), bad_slots),
        **shape_fields,
        **file_retry_fields(task_job, data["state"]),
        "native_layout": native_layout_projection(data["state"].get("native_template"), data["state"].get("structure")),
        "messages": revised_messages(data), "files": files, "task": task, 'controls': control, 'execution_runtime': runtime,
        "listening_audio": listening_audio,
        "undo": {"command_id": undo["command_id"], "available": True} if undo else None,
        "review": {"status": "UNKNOWN", "reason": "审核意见可查看；正式审批因缺少可信审核身份而禁用"},
        "capabilities": {"can_message": True, "can_upload": True, "can_generate": can_generate,
            "can_review": False, "can_export": bool(data["exam_id"] == "current" and task
                and task.get("status") == "COMPLETED" and task_job and task_job.get("exam_id") == "current"
                and isinstance(task_job.get("slots"), list)), "generation_reason": reason,
            "reason": "审核仅显示受信检查，审批通过未开放；成卷导出复用现有浏览器选项"}}


def _workflow_projection(raw, state=None):
    if not isinstance(raw, dict): return None
    allowed = ("stage", "summary", "missing_fields", "spec_revision", "confirmed_structure_version", "plan_id", "generation_job_id", "render_fit_report", "generation_mode", "requires_teacher_review", "review_item_count", "score_derivation")
    result = {key: copy.deepcopy(raw[key]) for key in allowed if key in raw}
    from .structure_evidence import project_current_workflow_evidence
    return project_current_workflow_evidence(result, state or {})
