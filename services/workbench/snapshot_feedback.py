"""Safe non-content task feedback helpers for the workbench snapshot."""
def _stage_for_kind(job_kind):
    return {"material_understanding": "understanding", "planning": "planning", "workbench_message": "routing", "template_parse": "parsing"}.get(job_kind, "generation")


def _safe_task_error(status):
    return {"FAILED": "出卷任务未能完成；不会自动重发模型请求。",
        "PARTIAL_FAILED": "部分题目未能完成，未生成完整试卷文件。",
        "CANCELLED": "任务已取消，未生成完整试卷文件。",
        "RECONCILING": "上游结果尚未确认；正在只读核对。"}.get(status)


def _safe_job_feedback(job, counts, stage):
    message = {"understanding": "正在理解教材、材料与要求", "planning": "正在规划整卷", "generation": "正在生成题目",
        "requirements": "正在理解命题要求", "routing": "正在处理这条指令", "rendering": "正在整理下载文件"}.get(stage)
    if stage == "generation":
        from .progress import generation_feedback_message
        message = generation_feedback_message(job) or message
    value = {"message": message, **counts}
    if type(job.get("current_step")) is int and 1 <= job["current_step"] <= 100:
        value["step"] = job["current_step"]
    for field in ("started_at", "updated_at"):
        raw = job.get(field)
        if isinstance(raw, str) and 0 < len(raw) <= 40: value[field] = raw
    events = job.get("feedback", {}).get("events") if isinstance(job.get("feedback"), dict) else None
    if isinstance(events, list):
        cleaned = [{"at": str(item["at"])[:40], "stage": str(item.get("stage"))[:20],
                    "message": str(item.get("message"))[:80]}
                   for item in events if isinstance(item, dict) and item.get("at") and item.get("message")]
        if cleaned: value["events"] = cleaned[-6:]
    spec = job.get("spec_snapshot") or {}
    sections = spec.get("sections") if isinstance(spec, dict) else None
    if isinstance(sections, list): value["section_count"] = len(sections)
    return value


