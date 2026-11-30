"""Handle teacher single-click submission of missing requirements."""
from __future__ import annotations

import re
from typing import Any, Dict
from fastapi import HTTPException

from services.workbench.repository import WorkbenchConflict, WorkbenchRepository
from services.workbench.generation_workflow import GenerationWorkflowService
from services.curriculum import curriculum_service
from services.exam.spec_service import SpecService
from services.regions.catalog import _CATALOG, DATA_VERSION, validate_region
from services.workbench.guidance_facts import known_facts
from services.workbench.guidance_values import grade_coordinates, validate_textbook, scope_topics


def _resolve_region(val: Any) -> dict:
    if isinstance(val, dict) and "province_code" in val and "city_code" in val:
        try:
            return validate_region({"province_code": val["province_code"], "city_code": val["city_code"],
                                   "data_version": val.get("data_version", DATA_VERSION)})
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
    clean = str(val or "").strip()
    matches = [(p, c) for p in _CATALOG["provinces"] for c in p["cities"]
               if clean and (clean == c["name"] or clean == p["name"] + c["name"])]
    if len(matches) == 1:
        p, c = matches[0]
        return {"province_code": p["code"], "city_code": c["code"], "data_version": DATA_VERSION}
    raise HTTPException(422, "目标地区未提供或无法唯一匹配，请填写完整省市")


def _term_key(value: str | None) -> str:
    """Compare terms ignoring spacing and curriculum prefixes (上册 vs 选择性必修 上册)."""
    text = ''.join(str(value or '').split())
    for prefix in ('选择性必修', '必修', '选修'):
        if text.startswith(prefix) and len(text) > len(prefix):
            text = text[len(prefix):]
    return text


def _resolve_material(subject: str, grade: str, module: str, supplied_id: str | None, textbook: str | None = None) -> tuple[str, str]:
    if supplied_id:
        mat = curriculum_service.repo.get_material_by_id(supplied_id)
        if mat and mat.is_visible and (mat.subject_name, mat.grade_name, mat.term_name) == (subject, grade, module):
            return mat.id, mat.title
        if (mat and mat.is_visible and (mat.subject_name, mat.grade_name) == (subject, grade)
                and _term_key(mat.term_name) == _term_key(module)):
            return mat.id, mat.title
        if not mat or not mat.is_visible:
            raise HTTPException(422, "所选教材不存在或已下架，请重新选择教材")
        raise HTTPException(422, "指定教材与学科、年级或册次不一致：所选教材为「"
            f"{mat.subject_name}·{mat.grade_name}·{mat.term_name}」，"
            f"当前填写为「{subject}·{grade}·{module}」")
    from services.curriculum.service import _term_key
    candidates = []
    for material in curriculum_service.repo.get_all_materials():
        if (not material.is_visible or (material.subject_name, material.grade_name) != (subject, grade)
                or _term_key(material.term_name) != _term_key(module)):
            continue
        if textbook:
            try:
                validate_textbook(textbook, material.title)
            except HTTPException:
                continue
        candidates.append(material)
    if len(candidates) == 1:
        return candidates[0].id, candidates[0].title
    if len(candidates) > 1:
        raise HTTPException(422, "存在多本匹配教材，请明确教材版本或教材编号")
    raise HTTPException(422, "未找到该学科、年级、册次和版本的可用教材，请核对要求")


def submit_guidance_values(session_id: str, target_version: int, values: Dict[str, Any],
                           confirm_and_continue: bool, acknowledge_source: bool,
                           idempotency_key: str) -> None:
    repo = WorkbenchRepository()
    session = repo.get(session_id)
    if not session:
        raise HTTPException(404, "工作会话不存在")
    if session.get("exam_id") in (None, "current"):
        raise HTTPException(422, "对话式全流程仅用于独立工作会话")
    if session["version"] != target_version:
        raise HTTPException(409, f"工作会话版本已变化（当前 v{session['version']}，提交期望 v{target_version}）")

    structure = session.get("structure") or (session.get("state") or {}).get("structure") or {}
    # DEV-032：按用户要求，撤销本轮新增的待核对项前置拒绝。
    known = known_facts(session, SpecService.get_spec(session["exam_id"]), structure)
    known.pop("title", None)
    if "material_id" not in values and any(key in values and values[key] != known.get(key)
            for key in ("subject_label", "grade_label", "module", "textbook")):
        known.pop("material_id", None)
    values = {**known, **values}
    changes = {}
    if "title" in values:
        title = values["title"]
        if not isinstance(title, str) or not title.strip() or len(title.strip()) > 100:
            raise HTTPException(422, "试卷标题须为1至100个字符")
        changes["title"] = title.strip()
    if not acknowledge_source and structure.get("template_id"):
        try:
            from services.template_documents.repository import TemplateDocumentRepository
            bundle = TemplateDocumentRepository().get_source_bundle(structure["template_id"])
            acknowledge_source = bool(bundle and bundle.get("complete")
                                      and not (bundle.get("errors") or []) and bundle.get("pages"))
        except Exception:
            pass
    changes["grade_label"] = values.get("grade_label")
    raw_mod = str(values.get("module") or "").strip()
    changes["module"] = raw_mod if any(prefix in raw_mod for prefix in ("选择性必修", "必修", "选修")) else (
        "上册" if "上" in raw_mod else ("下册" if "下" in raw_mod else raw_mod))
    known = session.get("state", {}).get("known_values", {}) if session.get("state") else {}
    tb = str(values.get("textbook") or "")
    inferred_sub = "语文" if "语文" in tb else ("数学" if "数学" in tb else ("英语" if "英语" in tb else None))
    hdr_title = str(structure.get("header", {}).get("title") or "")
    title_sub = "语文" if "语文" in hdr_title else ("数学" if "数学" in hdr_title else ("英语" if "英语" in hdr_title else None))
    changes["subject_label"] = values.get("subject_label") or inferred_sub or known.get("subject_label") or title_sub

    if not all(changes.get(k) for k in ("subject_label", "grade_label", "module")):
        raise HTTPException(422, "请补充学科、年级和册次")
    mat_id, title = _resolve_material(changes["subject_label"], changes["grade_label"],
                                      changes["module"], values.get("material_id"), values.get("textbook"))
    changes["material_id"] = mat_id
    validate_textbook(values.get("textbook"), title)
    changes["textbook"] = title
    changes["region"] = _resolve_region(values.get("region"))

    if not values.get("purpose"):
        raise HTTPException(422, "请补充考试用途")
    raw_purp = values.get("purpose")
    purposes = {"diagnosis", "formal", "practice", "review"}
    if not isinstance(raw_purp, str):
        raise HTTPException(422, "考试用途须为字符串")
    if raw_purp in purposes:
        changes["purpose"] = raw_purp
    elif any(k in str(raw_purp) for k in ("期末", "期中", "正式")):
        changes["purpose"] = "formal"
    elif "复习" in str(raw_purp):
        changes["purpose"] = "review"
    else:
        raise HTTPException(422, "考试用途不受支持")

    changes["curriculum_system"] = values.get("curriculum_system") or "中国大陆普通教育"
    hdr_dur = structure.get("header", {}).get("duration_minutes")
    raw_duration = values["duration_minutes"] if "duration_minutes" in values else hdr_dur
    if isinstance(raw_duration, bool) or not str(raw_duration or '').isdigit():
        raise HTTPException(422, "请提供正整数考试时长")
    changes["duration_minutes"] = int(raw_duration)

    if changes["duration_minutes"] <= 0:
        raise HTTPException(422, "请提供正整数考试时长")
    if "total_score_x100" in values:
        score = values["total_score_x100"]
        if not isinstance(score, int) or isinstance(score, bool) or score <= 0:
            raise HTTPException(422, "总分须为正整数百分分值")
        changes["total_score_x100"] = score
    elif not structure.get("header", {}).get("total_score_x100"):
        raise HTTPException(422, "请补充总分后继续")
    raw_scope = values.get("taught_scope")
    topics = scope_topics(raw_scope)
    from services.requirements.integration import interpreted_changes
    try: interpreted_changes(session, values, changes)
    except ValueError as exc: raise HTTPException(422, str(exc)) from exc

    changes["stage"], changes["stage_year"] = grade_coordinates(changes["grade_label"])

    command_id = f"guidance:{idempotency_key}"
    scope_desc = "、".join(topics)
    teacher_text = f"确认采用模板，确认本次已学范围（{scope_desc}）并开始生成试卷。{'页数完整已核对。' if acknowledge_source else ''}"
    args = {
        "changes": changes,
        "confirm_template": bool(confirm_and_continue),
        "authorize_generation": bool(confirm_and_continue),
    }

    try:
        from .template_completion import missing_fields, queue_completion, teacher_requirements
        # All sources are retained in the confirmed interpretation, not legacy hints.
        if confirm_and_continue:
            from .execution_runtime import require_background
            require_background(session_id, command_id + ':template-completion', 'message')
        if confirm_and_continue and structure and missing_fields(structure):
            queue_completion(repo, session, command_id, args, teacher_text)
            return
        GenerationWorkflowService.advance(repo, session, command_id, args, teacher_text)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
