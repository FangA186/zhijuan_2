"""Guidance state derivation and single-click requirement confirmation."""
from __future__ import annotations

import copy
import re
from typing import Any, Dict, List, Optional
from fastapi import HTTPException

from services.workbench.workflow_policy import missing_requirements, explicit_generation, negative_generation_request
from services.workbench.template_binding import project_structure
from services.workbench.guidance_facts import known_facts


def derive_session_guidance(data: Dict[str, Any], spec: Optional[Dict[str, Any]],
                            task: Optional[Dict[str, Any]], workflow: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    state = data.get("state") or {}
    structure = state.get("structure") or data.get("structure")
    files = data.get("files") or []
    has_original = any(f.get("kind") == "original" for f in files)
    task_status = task.get("status") if task else None

    # Intent persistence check
    initial_intent = bool(state.get("initial_intent"))
    if not initial_intent:
        for msg in data.get("messages", []):
            if msg.get("role") == "user" and explicit_generation(msg.get("text", "")):
                initial_intent = True
                break

    if not has_original and not structure:
        return None

    stage = "pending_upload"
    status_label = "待上传参考卷"
    if has_original and not structure:
        if task_status in {"FAILED", "PARTIAL_FAILED", "CANCELLED"}:
            stage, status_label = "blocked", "参考卷解析失败 · 待修复"
        elif task_status == "RECONCILING":
            stage, status_label = "parsing", "参考卷解析结果待核对"
        elif task_status in {"RUNNING", "QUEUED", "PAUSED"}:
            stage, status_label = "parsing", "参考卷解析中"
        else:
            stage, status_label = "parsing", "参考卷已接收 · 待结构提取"
    elif task_status in {"RUNNING", "QUEUED", "RECONCILING"} and task.get("stage") == "parsing":
        stage = "parsing"
        status_label = "参考卷解析中"
    elif task and task.get('stage') == 'requirements':
        stage = 'in_progress' if task_status in {'QUEUED', 'RUNNING', 'RECONCILING'} else 'ready_for_input'
        status_label = {'QUEUED': '需求理解排队中', 'RUNNING': '正在理解要求 · 尚未出题',
                        'RECONCILING': '需求理解结果待核对', 'FAILED': '需求理解失败',
                        'PAUSED': '需求理解已暂停', 'CANCELLED': '需求理解已取消',
                        'COMPLETED': '需求理解完成 · 待确认'}.get(task_status, '待确认要求')
    elif structure and task_status == "COMPLETED" and not workflow:
        stage = "ready_for_input"
        status_label = "待补充要求"
    elif task and task.get('kind') == 'template_completion':
        if task_status in {'QUEUED', 'RUNNING', 'RECONCILING'}:
            stage = 'in_progress'
            status_label = '补齐结果待核对' if task_status == 'RECONCILING' else '正在补齐题型与分值'
        else:
            stage = 'ready_for_input'
            status_label = '补齐阶段已结束' if task_status == 'COMPLETED' else '题型与分值补齐未完成'
    elif (workflow and workflow.get('stage') == 'blocked'
          and (state.get('workflow') or {}).get('failure_reason') == 'LAYOUT_NOT_LOCKED'
          and not state.get('native_template')
          and (state.get('reference_layout') or {}).get('status') != 'LOCKED'):
        stage, status_label = 'blocked', '等待参考版式处理'
    elif workflow:
        wf_stage = workflow.get("stage")
        if wf_stage in {"planning", "generating", "rendering", "reconciling"} or task_status in {"RUNNING", "QUEUED", "RECONCILING"}:
            stage = "in_progress"
            status_label = "生成调用对账中" if wf_stage == "reconciling" or task_status == "RECONCILING" else "试卷生成中"
        elif wf_stage == "completed" or (task_status == "COMPLETED" and wf_stage == "ready"):
            stage = "completed"
            status_label = "成卷已生成"
        elif wf_stage == "failed" or task_status in {"FAILED", "PARTIAL_FAILED", "CANCELLED"}:
            stage = "ready_for_input"
            status_label = "待重建文件" if (state.get("workflow") or {}).get("failed_stage") == "rendering" else "待重新出卷"
        else:
            stage = "ready_for_input"
            status_label = "待补充要求"
    elif structure:
        stage = "ready_for_input"
        status_label = "待补充要求"

    template_summary = None
    if structure:
        header = structure.get("header") or {}
        sections = structure.get("sections") or []
        leaves_count = sum(_count_leaves(s.get("questions") or []) for s in sections)
        q_types = list(dict.fromkeys(q.get("kind") for s in sections for q in s.get("questions") or [] if q.get("kind")))
        template_summary = {
            "template_id": structure.get("template_id"),
            "version": structure.get("version"),
            "title": header.get("title", ""),
            "total_score_x100": header.get("total_score_x100"),
            "duration_minutes": header.get("duration_minutes"),
            "source_region": header.get("source_region"),
            "section_count": len(sections),
            "question_count": leaves_count,
            "question_types": q_types,
        }

    draft = (workflow.get("draft") if workflow else None) or state.get("draft") or {}
    missing = missing_requirements(draft, confirmed=bool(workflow and workflow.get("confirmed_template"))) if structure else []

    _, review_items = project_structure(structure) if structure else ({}, [])
    blocking_reasons = list(dict.fromkeys(item["message"] for item in review_items if item.get("blocking")))

    if stage == "blocked" and not structure:
        blocking_reasons.append("原卷已保存，结构解析未完成；请先修复解析问题。")
    from services.exam.english_constraints import is_english
    if spec and is_english(spec) and not isinstance(spec.get("english_constraints"), dict):
        blocking_reasons.append("词表页功能已关闭：英语词汇难度按年级控制，生成结果需教师复核，不声称已匹配教材词表。")
    from .layout_review_summary import review_reason
    reason = review_reason((state.get("reference_layout") or {}).get("layout"))
    if reason and stage in {"blocked", "ready_for_input", "in_progress"} and not (
            (state.get("reference_layout") or {}).get("status") == "LOCKED"):
        blocking_reasons.append(reason)
    derivation = (workflow or {}).get("score_derivation") or []
    if derivation:
        blocking_reasons.append("本次有分值是按大题合计均分推定（" + "；".join(
            f"{item.get('section')}：{item.get('count')} 题共 {item.get('total_x100', 0) / 100:g} 分" for item in derivation[:3]) +
            "），请按原卷评分标准复核。")
    analysis_names = [str(f.get("name") or "") for f in files
                      if f.get("kind") == "original" and re.search(r"解析|答案|教师版|详解", str(f.get("name") or ""))]
    if analysis_names:
        blocking_reasons.append("上传文件看起来是解析/答案版（" + "、".join(analysis_names[:2]) +
            "）：学生卷可能混入解析文字，请在材料核对时确认，或改传学生空白版。")

    from .requirements_hint import requirements_hint
    guidance = {
        "stage": stage,
        "status_label": status_label,
        "initial_intent": initial_intent,
        "template_summary": template_summary,
        "known_values": known_facts(data, spec, structure, workflow),
        "missing_fields": missing,
        "blocking_reasons": blocking_reasons,
        "confirmed_summary": workflow.get("confirmed_summary") if workflow else None,
    }
    from .duration_sources import apply_guidance
    apply_guidance(data, guidance)
    source_completeness = None
    if structure and structure.get("template_id"):
        try:
            # Read only the small completeness facts; loading the whole 39-page
            # bundle on every five-second snapshot would be wasteful.
            from services.api.repositories import PostgresJobRepository
            repo = PostgresJobRepository()
            with repo.psycopg.connect(repo.dsn) as conn:
                row = conn.execute(
                    "SELECT source_bundle->>'complete', source_bundle->'pages', source_bundle->'errors' "
                    "FROM exam_template_document_sources WHERE template_id=%s",
                    (structure["template_id"],)).fetchone()
            if row:
                pages, errors = row[1], row[2]
                source_completeness = {
                    "complete": row[0] == "true" and not (errors if isinstance(errors, list) else []),
                    "pages": len(pages) if isinstance(pages, list) else 0,
                }
        except Exception:
            source_completeness = None
    guidance["source_completeness"] = source_completeness
    hint = requirements_hint(state, data)
    if hint:
        guidance["requirements_hint"] = hint
    known = guidance["known_values"]
    if (not known.get("material_id") and known.get("subject_label")
            and known.get("grade_label") and known.get("module")):
        from services.curriculum import curriculum_service
        candidates = [m for m in curriculum_service.repo.get_all_materials()
                      if m.is_visible and (m.subject_name, m.grade_name, m.term_name)
                      == (known["subject_label"], known["grade_label"], known["module"])]
        if len(candidates) == 1:
            known["material_id"] = candidates[0].id
            known["textbook"] = candidates[0].title
    merged = {**known, **draft}
    if hint and hint.get("scope") and not merged.get("taught_scope"):
        merged["taught_scope"] = {"topics": [hint["scope"]], "scope_confirmed": True}
    missing = missing_requirements(merged, confirmed=bool(workflow and workflow.get("confirmed_template")))
    # These are either derived by the server or satisfied by the submit action
    # itself; listing them as missing fields makes the form look unfinished.
    guidance["missing_fields"] = [label for label in missing
                                  if label not in {"年级序号", "课程标准", "确认本会话上传的模板结构"}]
    return guidance


def _count_leaves(questions: List[Dict[str, Any]]) -> int:
    total = 0
    for q in questions:
        children = q.get("children") or []
        total += _count_leaves(children) if children else 1
    return total
