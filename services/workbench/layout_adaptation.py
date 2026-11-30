"""Bounded overflow-only content revision with existing question validation."""
from __future__ import annotations

import copy
from datetime import datetime, timezone

from services.api.repositories import PostgresJobRepository
from services.exam.question_service import QuestionService
from services.workbench.reference_layout_content import generated_content
from services.workbench.reference_layout_renderer import LayoutRenderError, render_reference_template
from .layout_jobs import LayoutJobRepository
from .repository import WorkbenchRepository


def _children(question):
    for child in question.get("children", []):
        yield child
        yield from _children(child)


def _replace_group(candidate, generated, template_ids, replace_material=False):
    revised = copy.deepcopy(candidate)
    generated_children = {child.get("template_slot_id"): child for child in _children(generated["public"])}
    targets = [generated_children.get(template_id) for template_id in template_ids]
    if any(child is None for child in targets): raise ValueError("修订结果缺少指定子题")
    replacements = {child["template_slot_id"]: child for child in targets}
    target_ids = {child.get("local_id") for child in targets}
    def apply(parent):
        for index, child in enumerate(parent.get("children", [])):
            key = child.get("template_slot_id")
            if key in replacements: parent["children"][index] = copy.deepcopy(replacements[key])
            else: apply(child)
    apply(revised["public"])
    if replace_material:
        revised["public"]["prompt"] = copy.deepcopy(generated["public"].get("prompt", []))
    answers = {answer.get("local_question_id"): answer for answer in generated.get("private", {}).get("answers", [])}
    updated = {key: copy.deepcopy(value) for key, value in answers.items() if key in target_ids}
    current = revised.get("private", {}).get("answers", [])
    revised["private"]["answers"] = [updated.get(row.get("local_question_id"), row) for row in current]
    if target_ids - {row.get("local_question_id") for row in revised["private"]["answers"]}:
        raise ValueError("修订结果缺少指定子题答案")
    return revised


def apply_overflow_revisions(items, generation, rows, *, generate, update):
    if generation.get("generation_mode", generation.get("spec_snapshot", {}).get("generation_mode", "full")) == "student_only":
        raise ValueError("学生卷草稿暂不支持旧版答案驱动排版修订；没有调用模型")
    by_result = {row["slot_id"]: row for row in rows}
    slots = {slot["slot_id"]: slot for slot in (generation.get("plan_snapshot") or {}).get("slots", [])}
    grouped = {}
    for item in items: grouped.setdefault(item["generation_slot_id"], []).append(item)
    changed = []
    for slot_id, targeted in grouped.items():
        row, slot = by_result.get(slot_id), slots.get(slot_id)
        if not row or not slot or row.get("edit_revision") != targeted[0]["expected_edit_revision"]:
            raise ValueError("超出题目或题目版本已变化，请重新评估版式")
        old = row["candidate"]
        targets = [item for item in targeted if not item.get("is_material")]
        has_material = any(item.get("is_material") for item in targeted)
        instruction = ("只压缩列出的共享材料和/或溢出子题以适配对应空间；保留材料事实、题型、分值、考查要求、正确答案和评分规则，不改其它子题。"
            if has_material else "只压缩指定题区文字以适配给定空间；保留题型、分值、知识考查、正确答案和评分规则，不改其它子题。")
        request = {"instruction": instruction,
            "previous_candidate": old, "overflow_regions": [{key: item.get(key) for key in
                ("question_ref", "template_slot_id", "material_group_id", "is_material", "content_capacity")} for item in targeted]}
        result = generate(old["public"]["local_id"], slot, request)
        candidate = result.get("candidate", result)
        if slot.get("kind") == "material_group":
            candidate = _replace_group(old, candidate, [item["template_slot_id"] for item in targets], has_material)
        saved = update(candidate, old["public"]["local_id"], row["edit_revision"])
        changed.extend(item["question_ref"] for item in targeted)
    return changed


def _event(jobs, job_id, event):
    kind = event.get("event")
    if kind not in {"hermes_run_admitted", "completed"}: return
    current = jobs.jobs.get_by_job_id(job_id)
    if not current or current.get("status") != "RUNNING": return
    run_id = event.get("run_id")
    if run_id and run_id not in current.setdefault("run_ids", []): current["run_ids"].append(run_id)
    if kind == "completed" and isinstance(event.get("usage"), dict):
        current.setdefault("usage_runs", []).append({"task_ref": event.get("task_ref"),
            "usage": event["usage"], "source": event.get("usage_source", "adapter")})
        current["usage_status"] = "reported"
    current["version"] += 1
    current["updated_at"] = datetime.now(timezone.utc).isoformat()
    jobs.jobs.replace(current, current["version"] - 1)


def run_reference_layout_adaptation(job_id, *, repository=None, question_service=None):
    jobs = LayoutJobRepository(repository); service = question_service or QuestionService
    job = jobs.jobs.get_by_job_id(job_id)
    if not job or job.get("job_kind") != "reference_layout_adaptation" or job.get("status") != "QUEUED": return
    job = jobs.start(job)
    if not job: return
    try:
        generation = jobs.jobs.get_by_job_id(job["generation_job_id"])
        if not generation or generation.get("status") != "COMPLETED": raise ValueError("原题目任务已变化")
        rows = jobs.jobs.results(job["generation_job_id"])
        def generate(local_id, slot, request):
            refs = {phase: f"{job_id}:{slot['slot_id']}:{phase}" for phase in ("author", "solver", "reviewer")}
            current = jobs.jobs.get_by_job_id(job_id)
            current["task_refs"] = refs
            current["version"] += 1
            jobs.jobs.replace(current, current["version"] - 1)
            result = service.generate_slot_result(local_id, job["session_id"], spec=generation["spec_snapshot"],
                slot=slot, task_refs=refs, run_event=lambda event: _event(jobs, job_id, event),
                revision_request=request)
            current = jobs.jobs.get_by_job_id(job_id)
            if result.get("usage"):
                current.setdefault("usage_runs", []).extend({"task_ref": taskref, "usage": usage}
                    for taskref, usage in result["usage"].items())
                current["usage_status"] = "reported"
                current["version"] += 1; jobs.jobs.replace(current, current["version"] - 1)
            return result
        def update(candidate, local_id, token):
            return service.update_candidate(candidate, job["session_id"], if_match=token)
        changed = apply_overflow_revisions(job["overflow_items"], generation, rows, generate=generate, update=update)
        session = WorkbenchRepository(jobs=jobs.jobs).get(job["session_id"])
        record = session["state"].get("reference_layout") or {}
        rows = jobs.jobs.results(job["generation_job_id"])
        content = generated_content(generation, rows, record, session["state"].get("structure") or {})
        try:
            from .reference_layout_docx_source import resolve_source_docx_for_render
            source_docx = resolve_source_docx_for_render(record)
            _, _, report = render_reference_template(record, content, source_docx=source_docx)
        except LayoutRenderError as exc: report = exc.fit_report
        adaptation = dict(record.get("adaptation") or {}, status="COMPLETED", changed_question_refs=changed,
            updated_at=datetime.now(timezone.utc).isoformat())
        if not jobs.update_session_layout(job["session_id"], job["template_id"], job["source_sha256"],
                dict(record, fit_report=report, adaptation=adaptation)):
            raise ValueError("锁定版式或原件来源已变化")
        jobs.finish(job, "COMPLETED", layout={"fit_report": report, "changed_question_refs": changed})
    except Exception as exc:
        unknown = getattr(exc, "status", None) in {"UNKNOWN", "RECONCILING"}
        status = "RECONCILING" if unknown else "FAILED"
        session = WorkbenchRepository(jobs=jobs.jobs).get(job["session_id"])
        record = session["state"].get("reference_layout") or {}
        adaptation = dict(record.get("adaptation") or {}, status=status, error=str(exc)[:240])
        jobs.update_session_layout(job["session_id"], job["template_id"], job["source_sha256"],
            dict(record, adaptation=adaptation))
        jobs.finish(job, status, error=str(exc))
