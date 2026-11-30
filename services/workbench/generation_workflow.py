"""Session-scoped conversational specification and generation admission."""
from __future__ import annotations

import copy
import re

from services.api.store import store_for_exam
from services.exam.spec_service import SpecService
from .workflow_policy import ALLOWED_SPEC_FIELDS, explicit_generation, missing_requirements, negative_generation_request
from .workflow_sections import _sections

_CONFIRM_TEMPLATE = re.compile(r"(?:确认|采用|按这份).{0,12}(?:模板|结构|参考卷)")
_NEGATIVE_CONFIRM = re.compile(r"(?:不|别|不要|未|暂不).{0,8}(?:确认|采用).{0,12}(?:模板|结构|参考卷|完整)")


class GenerationWorkflowService:
    """Stores teacher-confirmable draft data in the session, never in global current."""
    @classmethod
    def advance(cls, repository, session, command_id, args, teacher_text, *, expected_spec_revision=None):
        from services.draft_first.legacy_guard import assert_legacy_generation
        assert_legacy_generation(session)
        if not isinstance(args, dict) or set(args) - {"changes", "confirm_template", "authorize_generation", "retry_render"}:
            raise ValueError("工作流参数包含不允许的字段")
        if any(type(args.get(key, False)) is not bool for key in ("confirm_template", "authorize_generation", "retry_render")):
            raise ValueError("工作流确认字段必须是布尔值")
        if session.get("exam_id") in (None, "current"):
            raise ValueError("对话式全流程仅用于独立工作会话")
        exam_id = session["exam_id"]
        state = session.get("state", {})
        workflow = copy.deepcopy(state.get("workflow") or {})
        if workflow.get("stage") in {"planning", "generating", "rendering", "reconciling"}:
            raise ValueError("已有出卷任务正在执行或待对账；请先核对原任务，不会重新提交")
        if workflow.get("stage") in {"completed", "failed", "blocked"} or negative_generation_request(teacher_text):
            workflow.pop("authorization", None)
        if args.get("retry_render") and re.search(r"(?:重试|重新生成).{0,8}(?:本地)?(?:文件|试卷)", teacher_text):
            if workflow.get("stage") != "failed" or workflow.get("failed_stage") != "rendering" or not workflow.get("generation_job_id"):
                raise ValueError("当前没有可本地重试的已完成题目任务")
            workflow["stage"] = "rendering"
            workflow["summary"] = "正在从已完成题目本地重建文件；不会重新调用模型。"
            task = {"id": workflow["generation_job_id"], "status": "RUNNING", "stage": "rendering", "progress": None}
            repository.save_workflow(session["session_id"], session["version"], workflow, task=task)
            return "PENDING", "正在从已完成题目本地重建文件；不会重新调用模型。", None, task, None, None
        from services.requirements.integration import assert_confirmed_advance
        assert_confirmed_advance(session, args.get("changes") or {})
        draft = copy.deepcopy(workflow.get("draft") or {})
        changes = copy.deepcopy(args.get("changes"))
        has_supplied_total = isinstance(changes, dict) and "total_score_x100" in changes
        supplied_total = changes.pop("total_score_x100", None) if has_supplied_total else None
        if changes is not None:
            if not isinstance(changes, dict):
                raise ValueError("规格字段不在工作流允许范围")
            changes.pop("sections", None)
            if set(changes) - ALLOWED_SPEC_FIELDS:
                raise ValueError("规格字段不在工作流允许范围")
            if any(key in draft and draft[key] != value for key, value in changes.items()):
                workflow.pop("authorization", None)
            if isinstance(changes.get("taught_scope"), dict):
                scope = copy.deepcopy(changes["taught_scope"])
                scope["scope_confirmed"] = True  # Bound to the validated teacher confirmation above.
                changes = {**changes, "taught_scope": scope}
            draft.update(copy.deepcopy(changes))
            if changes.get("title"):
                workflow["title_command"] = command_id
        if args.get("authorize_generation") is True and explicit_generation(teacher_text):
            workflow["authorization"] = command_id
            workflow["generation_mode"] = "student_only"
        structure = session.get("structure") or state.get("structure") or {}
        if not draft.get("title"):
            draft["title"] = (structure.get("header") or {}).get("title") or None
        template_id = structure.get("template_id")
        confirmed = workflow.get("confirmed_template")
        if confirmed:
            from services.template_search.service import TemplateService
            selected = TemplateService.get_current_selection(exam_id)
            if not selected or any(selected.get(key) != confirmed.get(key) for key in
                    ("template_id", "template_version", "structure_version", "confirmation_id")):
                confirmed = None
                workflow.pop("confirmed_template", None)
                workflow.pop("authorization", None)
        if args.get("confirm_template") is True and _CONFIRM_TEMPLATE.search(teacher_text) and not _NEGATIVE_CONFIRM.search(teacher_text):
            prereqs = ("region", "material_id", "subject_label", "grade_label", "module", "purpose")
            if any(not draft.get(key) for key in prereqs):
                need = ["目标省市", "教材、学科、年级与册次", "考试用途"]
                summary = "确认模板前还需要补充：" + "、".join(need) + "。"
                workflow.update(stage="specification", draft=draft, summary=summary,
                    missing_fields=need, updated_by=command_id)
                repository.save_workflow(session["session_id"], session["version"], workflow)
                return "APPLIED", summary, None, None, None, None
            if not template_id or not any(item.get("template_id") == template_id
                    and item.get("kind") == "original" for item in session.get("files", [])):
                raise ValueError("模板必须来自当前会话已上传并解析的文件")
            draft, confirmed = cls._confirm_template(template_id, draft, structure, teacher_text, exam_id)
            if not explicit_generation(teacher_text): workflow.pop("authorization", None)
            elif args.get("authorize_generation") is True: workflow.update(authorization=command_id, generation_mode="student_only")
        from .workflow_scoring import record_derivation;record_derivation(workflow, draft, confirmed)
        if has_supplied_total:
            score_key = "total_score_x100" if confirmed else "score_x100"
            trusted_sections=(draft.get("sections") if confirmed else (session.get("structure") or state.get("structure") or {}).get("sections"))
            scores = [section.get(score_key) for section in trusted_sections or [] if isinstance(section, dict)]
            if not scores or len(scores) != len(trusted_sections or []) or any(type(score) is not int for score in scores):
                raise ValueError("当前模板总分尚不可核对")
            if type(supplied_total) is not int or supplied_total != sum(scores):
                raise ValueError("总分与当前模板不一致")
        workflow.update(stage="specification", draft=draft, confirmed_template=confirmed, updated_by=command_id)
        missing = missing_requirements(draft, confirmed=bool(confirmed));workflow["missing_fields"] = list(missing)
        if missing:
            awaiting_template = bool(template_id and missing == ["确认本会话上传的模板结构"])
            workflow["stage"] = "template_confirmation" if awaiting_template else "specification"
            ask = "还需要确认：" + "、".join(missing) + "。请直接在对话里补充；现在没有规划或生成试卷。"
            workflow["summary"] = ask
            repository.save_workflow(session["session_id"], session["version"], workflow)
            return "APPLIED", ask, None, None, None, {"kind": "workflow", "workflow": workflow}
        spec = cls._build_spec(draft, confirmed)
        if workflow.get("authorization"): spec["generation_mode"] = workflow.get("generation_mode", "full")
        revision = store_for_exam(exam_id).get_spec_revision() if expected_spec_revision is None else expected_spec_revision
        SpecService.update_spec(spec, exam_id=exam_id, expected_revision=revision)
        workflow.update(stage="ready", generation_mode=spec["generation_mode"], spec_revision=store_for_exam(exam_id).get_spec_revision())
        if not workflow.get("authorization"):
            summary = "规格与模板已就绪。请明确说“生成试卷”后，我才会提交规划与出卷。"
            workflow["summary"] = summary
            repository.save_workflow(session["session_id"], session["version"], workflow)
            return "APPLIED", summary, None, None, None, {"kind": "workflow", "workflow": workflow}
        from services.exam.planning_service import PlanningService
        plan = PlanningService.start(command_id, workflow["spec_revision"], exam_id=exam_id)
        workflow.update(stage="planning", plan_id=plan["job_id"], authorized_spec_revision=workflow["spec_revision"])
        workflow["summary"] = "规格和模板已核对，正在规划整卷。"
        task = {"id": plan["job_id"], "status": plan["status"], "stage": "planning", "progress": 0}
        repository.save_workflow(session["session_id"], session["version"], workflow, task=task)
        return "PENDING", "规格和模板已核对，正在规划整卷；不会重复提交同一会话的规划。", None, task, None, {"kind": "workflow", "workflow": workflow}
    @staticmethod
    def _confirm_template(template_id, draft, structure, text, exam_id):
        from services.template_search.service import TemplateService
        from services.regions import validate_region
        from services.curriculum.search_context import validate_search_context
        region = validate_region(draft.get("region"))
        curriculum = validate_search_context({"textbook_id": draft["material_id"],
            "subject": draft["subject_label"], "grade": draft["grade_label"], "volume": draft["module"]})
        from .workflow_scoring import scored_structure
        scored_structure, derived_scores = scored_structure(structure)
        snapshot = TemplateService.rehydrate_workbench_structure(template_id, scored_structure, exam_id=exam_id)
        snapshot = TemplateService.bind_workbench_context(template_id, target_region=region,
            curriculum=curriculum, purpose=draft["purpose"], exam_id=exam_id)
        adaptations = []
        if ("图片选择" in text and ("文字" in text or "纯文字" in text)
                and not re.search(r"(?:不要|别|不).{0,8}(?:转|改|换).{0,5}文字", text)):
            adaptations = [{"section_id": section["section_id"], "source_kind": "listening_image_selection",
                "target_kind": "single_choice", "teacher_confirmed": True}
                for section in snapshot["structure"]["sections"]
                if any(slot.get("source_kind") == "listening_image_selection"
                    or slot.get("question_type") == "listening_image_selection"
                    for slot in section.get("slots", []))]
        if adaptations:
            snapshot = TemplateService.apply_workbench_kind_mappings(template_id, adaptations,
                authorized_by=text, exam_id=exam_id)
        payload = {"template_version": snapshot["template_version"],
            "structure_version": snapshot["structure_version"], "target_region": region,
            "source_completeness_acknowledged": bool(re.search(r"(?:页数|原卷).{0,8}(?:完整|核对过)", text)
                and not re.search(r"(?:不完整|未核对|没核对)", text)),
            "acknowledge_region_difference": bool(re.search(r"地区差异.{0,6}(?:接受|确认)", text)
                and not re.search(r"(?:不接受|未确认|不要)", text))}
        selection = TemplateService.confirm(template_id, payload, exam_id=exam_id)
        draft = {**draft, "confirmed_template": selection, "curriculum": curriculum,
            "sections": _sections(snapshot, (draft.get("taught_scope") or {}).get("topics", []))}
        if derived_scores: draft["score_derivation"] = derived_scores
        return draft, selection

    @staticmethod
    def _build_spec(draft, confirmation):
        curriculum = draft.get("curriculum") or {}
        region = draft["region"]
        spec = {key: value for key, value in draft.items() if key in ALLOWED_SPEC_FIELDS}
        ref = {key: copy.deepcopy(confirmation[key]) for key in
            ("template_id", "template_version", "structure_version", "confirmation_id", "target_region")}
        scope = copy.deepcopy(draft["taught_scope"])
        scope.update({"scope_confirmed": True, "excluded_topics": scope.get("excluded_topics") or [], "permitted_methods": scope.get("permitted_methods") or []})
        spec.update({"generation_mode": "student_only", "confirmed_template": ref,
            "curriculum_system": draft["curriculum_system"],
            "stage": curriculum.get("stage_code") or draft.get("stage") or "junior",
            "stage_year": draft.get("stage_year"), "grade_label": curriculum.get("grade", draft["grade_label"]),
            "subject_code": draft.get("subject_code") or curriculum.get("subject_id"),
            "subject_label": draft.get("subject_label") or curriculum.get("subject"),
            "textbook": curriculum.get("textbook_title"), "material_id": curriculum.get("textbook_id"),
            "region": region, "sections": draft["sections"],
            "total_score_x100": sum(section["total_score_x100"] for section in draft["sections"]),
            "taught_scope": scope,
            "usage_context": draft.get("usage_context", "school_daily_exam"),
            "delivery_mode": draft.get("delivery_mode", "paper"),
            "difficulty_distribution": draft.get("difficulty_distribution", {"basic": 30, "medium": 50, "advanced": 20}),
            "output_preferences": draft.get("output_preferences", {"paper_size": "A4", "font_size_pt": 12, "include_answer_space": True}),
            "multiple_choice_partial_score_x100": draft.get("multiple_choice_partial_score_x100", 0)})
        spec.setdefault("title", "原创试卷")
        spec["textbook"], spec["module"] = curriculum["textbook_title"], curriculum["volume"]
        spec["duration_minutes"] = draft["duration_minutes"]
        return spec


from .generation_reconcile import reconcile_workbench_generation
