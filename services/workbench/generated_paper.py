"""Render verified generation results into public student and private script files."""
from __future__ import annotations

from io import BytesIO

from docx import Document
from docx.shared import Cm, Pt

from services.template_documents.source_conversion import docx_to_pdf


from .reference_layout_content import generated_content
from .reference_layout_renderer import LayoutRenderError, render_reference_template


def _student_docx(job, rows, reference_layout, structure, source_docx=None):
    spec = job["spec_snapshot"]
    plan = job["plan_snapshot"]
    slots = plan.get("slots") or []
    by_id = {row["slot_id"]: row["candidate"]["public"] for row in rows}
    expected = sum(section["count"] for section in spec["sections"])
    leaf_slots = sum(len(slot.get("child_slots", [])) if slot.get("kind") == "material_group" else 1
        for slot in slots)
    if leaf_slots != expected or len(by_id) != len(slots) or set(by_id) != {slot["slot_id"] for slot in slots}:
        raise ValueError("生成槽位或题目结果不完整")
    if sum(section["total_score_x100"] for section in spec["sections"]) != spec["total_score_x100"]:
        raise ValueError("整卷分值清单不一致")
    if any(not _matches_slot(by_id[slot['slot_id']], slot) for slot in slots):
        raise ValueError("生成题目与冻结槽位的题型、分值或身份不一致")
    if sum(_question_score(question) for question in by_id.values()) != spec['total_score_x100']:
        raise ValueError("生成题目总分与冻结规格不一致")
    if reference_layout.get('backend') == 'native_public_v1':
        from .native_generated import render_native_generated
        return render_native_generated(job, rows, reference_layout, structure, source_docx)
    if reference_layout.get('backend') == 'pdf_components_v1':
        from .pdf_component_workflow import render_pdf_generated
        return render_pdf_generated(job,rows,reference_layout,structure)
    content = generated_content(job, rows, reference_layout, structure)
    return render_reference_template(reference_layout, content, source_docx=source_docx)


def _teacher_script_docx(rows, slot_by_id, spec, job=None, structure=None):
    scripts = []
    for row in rows:
        slot = slot_by_id[row["slot_id"]]
        listening = (str(slot.get("source_kind", "")).startswith("listening_")
            or any(str(child.get("source_kind", "")).startswith("listening_")
                for child in slot.get("child_slots", []))
            or "听力" in str(slot.get("section_title", "")))
        if not listening:
            continue
        private = row["candidate"].get("private", {})
        script = private.get("listening_script") if isinstance(private, dict) else None
        if not script and job and job.get('generation_mode') == 'student_only':
            from services.exam.listening_material import script_for_job
            script = script_for_job(job, slot)
        if not isinstance(script, str) or not script.strip():
            raise ValueError("听力题缺少教师朗读稿，不能完整交付")
        label = str(slot.get('order', 0))
        if structure and job and (job.get('reference_layout_snapshot') or {}).get('mode') == 'native':
            from .native_template_workflow import question_slots
            mapping = question_slots(structure)
            selected = {s.get('template_slot_id') for s in slot.get('child_slots', []) or [slot]}
            labels = [str(q.get('number_label')) for section in structure['sections'] for q in section['questions']
                      if mapping.get(q['id']) in selected and q.get('number_label')]
            if labels: label = '、'.join(labels)
        scripts.append((label, script.strip()))
    if not scripts: return None
    document = Document(); _page_and_font(document, spec); document.add_heading("教师听力稿", 0)
    for order, script in scripts:
        document.add_heading(f"第 {order} 题", 1)
        document.add_paragraph(script)
    _apply_font_size(document, spec)
    output = BytesIO(); document.save(output)
    return output.getvalue()


def _page_and_font(document, spec):
    section = document.sections[0]
    paper = spec.get("output_preferences", {}).get("paper_size", "A4")
    section.page_width, section.page_height = (Cm(29.7), Cm(42)) if paper == "A3" else (Cm(21), Cm(29.7))
    size = spec.get("output_preferences", {}).get("font_size_pt", 12)
    document.styles["Normal"].font.size = Pt(size)


def _apply_font_size(document, spec):
    size = spec.get("output_preferences", {}).get("font_size_pt", 12)
    for paragraph in document.paragraphs:
        for run in paragraph.runs: run.font.size = Pt(size)


def render_generated_artifacts(job, rows, reference_layout, structure, source_docx=None):
    if job.get("status") != "COMPLETED": raise ValueError("整卷生成任务尚未完成")
    slots = job.get("slots") or []
    if any(slot.get("status") not in {"READY", "REVIEW_REQUIRED"} for slot in slots):
        raise ValueError("存在失败或未完成题目，不生成整卷文件")
    if len(rows) != len(slots): raise ValueError("题目结果数量与整卷槽位不一致")
    if not structure:
        raise LayoutRenderError({"status": "UNSUPPORTED", "accepted": False, "page_count": 0,
            "overflow": [], "issues": [{"code": "TEMPLATE_STRUCTURE_MISSING", "message": "缺少锁定模板结构"}]})
    try:
        public_docx, public_pdf, fit_report = _student_docx(job, rows, reference_layout, structure, source_docx)
    except LayoutRenderError:
        raise
    except ValueError as exc:
        report = getattr(exc, "report", None) or {}
        issues = []
        for failure in (report.get("failures") or [])[:12]:
            if not isinstance(failure, dict):
                continue
            issue = {"code": str(failure.get("code") or "CONTENT_BINDING_INVALID")[:80],
                     "message": str(exc)}
            owner = failure.get("owner") or failure.get("paragraph_id") or failure.get("row")
            if owner is not None:
                issue["owner"] = str(owner)[:120]
            if failure.get("net_points") is not None:
                issue["net_points"] = failure.get("net_points")
            issues.append(issue)
        if not issues:
            issues = [{"code": "CONTENT_BINDING_INVALID", "message": str(exc)}]
        raise LayoutRenderError({"status": "UNSUPPORTED", "accepted": False, "page_count": 0,
            "overflow": [], "issues": issues,
            "layout_hash": reference_layout.get("layout_hash"),
            "source_sha256": reference_layout.get("source_sha256"),
            "locked_version": reference_layout.get("version")}) from exc
    artifacts = [("student", "学生试卷.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", public_docx),
        ("student", "学生试卷.pdf", "application/pdf", public_pdf)]
    slot_by_id = {slot["slot_id"]: slot for slot in slots}
    student_only = (job.get("generation_mode") or job["spec_snapshot"].get("generation_mode")) == "student_only"
    script = _teacher_script_docx(rows, slot_by_id, job["spec_snapshot"], job=job, structure=structure)
    if script:
        artifacts.extend([("teacher_listening", "教师听力稿.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", script),
            ("teacher_listening", "教师听力稿.pdf", "application/pdf", docx_to_pdf(script))])
    return artifacts, fit_report


def question_leaf_count(question):
    children = question.get("children") or []
    return sum(question_leaf_count(child) for child in children) if children else 1


def _question_score(question):
    children = question.get("children") or []
    return sum(_question_score(child) for child in children) if children else question.get("score_x100", 0)


def _matches_slot(question, slot):
    if question.get("kind") != slot.get("kind") or question.get("section_id") != slot.get("section_id"):
        return False
    if question.get("order") != slot.get("order"):
        return False
    if question.get("kind") != "material_group":
        return (question.get("score_x100") == slot.get("score_x100")
            and question.get("template_slot_id") == slot.get("template_slot_id"))
    expected, actual = slot.get("child_slots") or [], question.get("children") or []
    return len(expected) == len(actual) and all(
        child.get("kind") == child_slot.get("kind")
        and child.get("score_x100") == child_slot.get("score_x100")
        and child.get("order") == child_slot.get("order")
        and child.get("template_slot_id") == child_slot.get("template_slot_id")
        for child, child_slot in zip(actual, expected))
