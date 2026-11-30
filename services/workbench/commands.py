"""Execute only validated workbench commands through existing business services."""
from __future__ import annotations

import json
import re

from services.api.store import store
from services.exam.spec_service import SpecService
from services.exam.blueprint_service import BlueprintService
from services.exam.planning_service import PlanningService
from services.exam.job_service import GenerationJobService
from services.exam.question_service import QuestionService
from services.workbench.repository import WorkbenchRepository
from services.workbench.structures import validate_structure

from .command_authority import _need_explicit, _requires_current, _SESSION_GENERATION_REASON
from .file_references import without_reference_labels, has_substantive_instruction


def execute(operation, args, text, session, command_id, repository=None):
    text = without_reference_labels(text, session.get('file_references'))
    if session.get('state',{}).get('workflow_mode')=='draft_first_v1' and operation in {'generate','plan','confirm_plan','advance_workflow'}:
        return 'REJECTED','请到考试设置保存后，在AI出题页开始生成。',None,None,None,None
    if operation == "clarify": return "REJECTED", args.get("summary") or "请补充希望修改的字段或目标。", None, None, None, None
    if session.get('file_references') and not has_substantive_instruction(text):
        return "REJECTED", "本条只有文件引用，未授权修改；请明确说明希望执行的操作。", None, None, None, None
    if session.get("exam_id") != "current" and _requires_current(operation, args):
        return "REJECTED", _SESSION_GENERATION_REASON + "本次操作未执行，也未触碰全局当前试卷。", None, None, None, None
    if not _need_explicit(operation, text):
        return "REJECTED", "该操作需要你在本条指令中明确提出；没有执行任何更改。", None, None, None, None
    if operation == "advance_workflow":
        from .generation_workflow import GenerationWorkflowService
        return GenerationWorkflowService.advance(repository or WorkbenchRepository(), session,
            command_id, args, text)
    if operation == "update_spec":
        changes = args.get("changes")
        if not isinstance(changes, dict) or not changes: raise ValueError("规格修改内容为空")
        current = SpecService.get_spec()
        if all(current.get(key) == value for key, value in changes.items()):
            return "APPLIED", "请求字段已保存为指定值，没有重复写入。", None, None, None, None
        if session.get("spec_revision") != store.get_spec_revision(): raise RuntimeError("规格版本已变化，请重读后再发送")
        saved = SpecService.update_spec({**current, **changes}, expected_revision=session["spec_revision"])
        return ("APPLIED", "已通过规格服务保存字段：" + "、".join(changes), None, None, None,
            {"kind": "spec", "before": current, "after_revision": store.get_spec_revision()})
    if operation == "update_question":
        candidate = args.get("candidate")
        local_id = args.get("question_id")
        current = QuestionService.get_candidate(local_id, "current") if isinstance(local_id, str) else None
        if not current or not isinstance(candidate, dict) or candidate.get("public", {}).get("local_id") != local_id:
            raise ValueError("题目版本或目标题号无法核对")
        token = candidate.get("edit_revision")
        if token != current.get("edit_revision"):
            if {key: value for key, value in current.items() if key != "edit_revision"} == {key: value for key, value in candidate.items() if key != "edit_revision"}:
                return "APPLIED", f"第 {local_id} 题的修改已保存，没有重复写入。", None, None, None, None
            raise RuntimeError("题目版本已变化，请重读后再发送")
        candidate = {key: value for key, value in candidate.items() if key != "edit_revision"}
        saved = QuestionService.update_candidate(candidate, "current", if_match=token)
        return ("APPLIED", f"已保存第 {local_id} 题的新版本；旧检查将重新失效。", [local_id], None, None,
            {"kind": "question", "question_id": local_id, "before": current,
             "after_revision": saved.get("edit_revision")})
    if operation == "update_structure":
        structure = validate_structure(args.get("structure"))
        if not session.get("structure") or structure.get("template_id") != session["structure"].get("template_id"):
            raise ValueError("结构目标模板与当前会话不一致")
        old = session["structure"]
        if structure.get("version") != old["version"]:
            if {**structure, "version": old["version"]} == old:
                return "APPLIED", "结构修改已保存，没有重复写入。", None, None, None, None
            raise RuntimeError("结构版本已变化，请重读后再发送")
        structure["version"] = old["version"] + 1
        from .blank_template import try_store_blank_files
        layout = session.get("state", {}).get("reference_layout")
        artifacts, fit_report = try_store_blank_files(structure, layout,
            preview=bool(layout and layout.get("status") != "LOCKED"))
        WorkbenchRepository().save_structure(session["session_id"], session["version"], structure,
            [{"template_id": structure["template_id"], "asset": item, "kind": item["kind"]} for item in artifacts],
            render_fit_report=fit_report)
        summary = "参考版式模板已重建。" if fit_report.get("status") == "FIT" else "结构已保存；版式需要重新核对，未生成空白卷。"
        return ("APPLIED", "结构校验通过。" + summary, ["旧结构文件"], None, None,
            {"kind": "structure", "before": old, "after_version": structure["version"]})
    if operation == "plan":
        job = PlanningService.start(command_id, store.get_spec_revision())
        return ("PENDING", f"真实规划任务已提交：{job['job_id']}（{job['status']}）。", None,
            {"id": job["job_id"], "status": job["status"], "stage": "planning", "progress": 0}, None, None)
    if operation == "confirm_plan":
        plan_id = args.get("plan_id")
        result = BlueprintService.confirm_blueprint(plan_id, expected_revision=store.get_spec_revision())
        return "APPLIED", f"蓝图 {result.get('plan_id', plan_id)} 已由蓝图服务确认。", None, None, None, None
    if operation == "generate":
        from .layout_workflow import freeze_layout_snapshot
        layout = freeze_layout_snapshot(session.get("state", {}).get("reference_layout") or {},
                                        session.get("state", {}).get("structure") or {})
        job = GenerationJobService.accept_job("current", reference_layout_snapshot=layout,
            workbench_session_id=session["session_id"])
        return ("PENDING", f"真实出卷任务已提交：{job['job_id']}（{job['status']}）。", None,
            {"id": job["job_id"], "status": job["status"], "stage": "generation", "progress": 0}, None, None)
    if operation == "review":
        results = QuestionService.get_validation("current")
        counts = {status: sum(1 for item in results.values() if item.get("overall_status") == status)
                  for status in ("PASS", "FAIL", "REVIEW")}
        return "APPLIED", f"受信检查结果：PASS {counts['PASS']}，FAIL {counts['FAIL']}，REVIEW {counts['REVIEW']}；这不是审批通过。", None, None, None, None
    if operation == "history_search":
        query = str(args.get("query", "")).strip()
        sessions = [item for item in WorkbenchRepository().list() if not query or query in item["title"]]
        rows = [*(f"历史会话：{item['title']} (session {item['session_id']})" for item in sessions[:10]),
                ]
        if session.get("exam_id") == "current":
            from services.exam.history_service import HistoryService
            exams = HistoryService.search(query, limit=10)
            rows.extend(f"已生成试卷：{item['title']} (job {item['job_id']})" for item in exams)
        return "APPLIED", "\n".join(rows) if rows else "没有找到匹配的已保存会话或实际归档试卷。", None, None, None, None
    if operation == "history_restore":
        if isinstance(args.get("session_id"), str):
            target = args["session_id"]
            selected = WorkbenchRepository().get(target)
            if not selected: raise ValueError("指定历史工作会话不存在")
            return ("APPLIED", f"已找到历史会话「{selected['title']}」，已附加会话内切换入口。", None, None,
                {"open_session_id": target}, None)
        target = args.get("job_id")
        if not isinstance(target, str): raise ValueError("需要明确指定搜索结果中的历史 job_id")
        from services.exam.history_service import HistoryService
        restored = HistoryService.restore(target, idempotency_key=command_id)
        undo = ({"kind": "history", "before_job_id": restored["previous_job_id"]}
                if restored["previous_job_id"] else None)
        summary = (f"已将历史 job {target} 恢复为新草稿 {restored['job_id']}；"
                   f"共 {restored['question_count']} 题，旧检查与审批已失效，所有题目待重新检查。")
        return "APPLIED", summary, ["历史检查", "历史审批"], None, None, undo
    if operation == "export":
        job = GenerationJobService.get_current_job("current")
        if not job or job.get("status") != "COMPLETED": raise ValueError("试卷尚未完整生成，不能导出")
        if re.search(r"docx|word|可编辑", text, re.I): raise ValueError("现有 DOCX 成卷导出仍未开放")
        export_type = "json" if "json" in text.casefold() else "teacher_pdf" if re.search(r"教师|答案|解析", text) else "student_pdf"
        return ("APPLIED", "已打开现有成卷导出选项，请确认导出格式并执行下载或打印。", None, None,
            {"export_type": export_type}, None)
    raise ValueError("工作台命令不在服务端 allowlist")


def apply_undo(repository, session_id, expected_version, action):
    session = repository.get(session_id)
    if not session or session["version"] != expected_version:
        raise RuntimeError("工作会话版本已变化，未撤销")
    from .workflow_policy import workflow_busy
    if workflow_busy(session.get("state", {})):
        raise RuntimeError("当前会话整卷流程仍在执行或待核对，暂不能撤销")
    if session.get("exam_id") != "current" and action.get("kind") != "structure":
        raise RuntimeError(_SESSION_GENERATION_REASON + "该操作未执行，也未触碰全局当前试卷。")
    if action["kind"] == "spec":
        current_revision = store.get_spec_revision()
        current = SpecService.get_spec()
        before = action["before"]
        if all(current.get(key) == value for key, value in before.items()): return expected_version
        if current_revision != action["after_revision"]: raise RuntimeError("规格又有新修改，不能安全撤销")
        SpecService.update_spec(before, expected_revision=current_revision)
        return expected_version
    if action["kind"] == "question":
        current = QuestionService.get_candidate(action["question_id"], "current")
        before = action["before"]
        if not current: raise RuntimeError("题目版本不存在，不能撤销")
        if {key: value for key, value in current.items() if key != "edit_revision"} == {
                key: value for key, value in before.items() if key != "edit_revision"}:
            return expected_version
        if current.get("edit_revision") != action["after_revision"]:
            raise RuntimeError("题目又有新修改，不能安全撤销")
        candidate = {key: value for key, value in before.items() if key != "edit_revision"}
        QuestionService.update_candidate(candidate, "current", if_match=current["edit_revision"])
        return expected_version
    if action["kind"] == "structure":
        current = session["structure"]
        before = action["before"]
        if current and {**current, "version": before["version"]} == before and current["version"] > action["after_version"]:
            return expected_version
        if current == before: return expected_version
        if not current or current.get("version") != action["after_version"]:
            raise RuntimeError("结构又有新修改，不能安全撤销")
        restored = {**before, "version": current["version"] + 1}
        from .blank_template import try_store_blank_files
        layout = session.get("state", {}).get("reference_layout")
        refs, fit_report = try_store_blank_files(restored, layout,
            preview=bool(layout and layout.get("status") != "LOCKED"))
        if not repository.save_structure(session_id, expected_version, restored,
                [{"template_id": restored["template_id"], "asset": ref, "kind": ref["kind"]} for ref in refs],
                render_fit_report=fit_report):
            raise RuntimeError("结构版本冲突，未撤销")
        return expected_version + 1
    if action["kind"] == "history":
        target = action.get("before_job_id")
        if not target: raise ValueError("恢复前没有可返回的历史试卷")
        from services.exam.history_service import HistoryService
        HistoryService.restore(target, idempotency_key=f"undo:{session_id}:{expected_version}")
        return expected_version
    raise ValueError("该业务命令不可撤销")
