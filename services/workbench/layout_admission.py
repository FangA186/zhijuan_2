"""Freeze the teacher-locked reference-layout identity before generation admission."""
from datetime import datetime, timezone

from services.exam.job_service import GenerationJobService
from .layout_workflow import freeze_layout_snapshot


def assistant_message(session, stage, text, job_id):
    return {"id": f"workflow:{session['exam_id']}:{job_id}:{stage}", "role": "assistant",
        "text": text, "created_at": datetime.now(timezone.utc).isoformat(),
        "execution": {"status": "APPLIED", "summary": text, "stage": stage}}


def block_summary(session):
    """Say what is missing and what the teacher can do; never imply a file exists."""
    state = session.get("state") or {}
    layout = state.get("reference_layout") or {}
    if not layout:
        return ("未生成学生卷：原卷没有可锁定的参考版式（含图片、旧式内嵌对象或无法识别的版式）。"
                "原件与已提取结构已保留；请换一份版式可识别的参考卷，或把该文件设为补充资料后重试。")
    issues = [item.get("message") for item in layout.get("issues") or []
              if isinstance(item, dict) and item.get("message")]
    detail = "；".join(issues[:2])
    return (f"未生成学生卷：参考版式未锁定（{layout.get('status') or 'UNKNOWN'}）"
            f"{'：' + detail if detail else ''}。原件与结构已保留，处理版式后可重试。")


def admit_generation(session, workflow, repository, exam_id, plan_id, assistant_message):
    try:
        if workflow.get("generation_mode") == "student_only" and session["state"].get("native_template"):
            from .native_template_workflow import native_admission
            layout = native_admission(session)
        else:
            layout = freeze_layout_snapshot(session["state"].get("reference_layout") or {},
                                            session["state"].get("structure") or {})
    except ValueError as exc:
        workflow.pop("authorization", None)
        summary = block_summary(session) if not str(exc).startswith("未生成学生卷") else str(exc)
        workflow.update(stage="blocked", summary=summary, failure_reason="LAYOUT_NOT_LOCKED")
        repository.save_workflow(session["session_id"], session["version"], workflow,
            assistant_message=assistant_message(session, "blocked", summary, plan_id))
        return None
    from services.reference_layout.fidelity_policy import DEFAULT
    if layout.get('mode') == 'native': layout = {**layout, 'fidelity_policy': DEFAULT}
    return GenerationJobService.accept_job(exam_id, reference_layout_snapshot=layout,
        workbench_session_id=session["session_id"])
