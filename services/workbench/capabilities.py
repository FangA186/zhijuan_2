"""Honest scoped capability projection for the conversational workbench."""


def generation_capability(exam_id, state):
    if exam_id == "current":
        return True, None
    workflow = state.get("workflow") if isinstance(state, dict) else None
    workflow = workflow if isinstance(workflow, dict) else {}
    stage = workflow.get("stage")
    if stage in {"planning", "generating", "rendering", "reconciling"}:
        return False, "当前任务正在处理或核对，请继续在对话中查看进度。"
    if stage == "completed":
        return False, "本会话整卷文件已生成；如需另一版，请在对话中提出新需求。"
    if stage == "failed" and workflow.get("failed_stage") == "planning":
        return False, "本次规划未完成；请在对话中核对输入后再明确请求生成。"
    if stage == "failed" and workflow.get("failed_stage") == "rendering":
        return False, "题目已完成但本地文件生成失败；可以在对话中要求重新生成文件，不会重调模型。"
    if stage == "ready" and workflow.get("authorization") and workflow.get("spec_revision") is not None:
        return True, ""
    fields = workflow.get("missing_fields")
    if isinstance(fields, list) and fields:
        return False, "还需在对话中补充：" + "、".join(str(item)[:80] for item in fields[:10]) + "。"
    return False, "请在对话中补充年级、教材、范围和考试时长，确认模板后明确请求生成试卷。"
