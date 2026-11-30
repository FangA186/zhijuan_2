"""Count actual leaf questions for generation progress and review summaries."""
import re


def slot_leaf_count(slot):
    children = slot.get("child_slots") if isinstance(slot, dict) else None
    return sum(slot_leaf_count(child) for child in children) if children else 1


def job_leaf_progress(job):
    slots = job.get("slots") or []
    total = sum(slot_leaf_count(slot) for slot in slots)
    complete = sum(slot_leaf_count(slot) for slot in slots
        if slot.get("status") in {"READY", "REVIEW_REQUIRED"})
    progress = min(99, int(complete * 100 / total)) if total else None
    if job.get("status") == "COMPLETED": progress = 100
    return {"progress": progress, "completed_questions": complete, "total_questions": total}


def question_leaf_count(question):
    children = question.get("children") or []
    return sum(question_leaf_count(child) for child in children) if children else 1


def generation_feedback_message(job):
    """Project phase identity only; activity content may contain private material."""
    if job.get("status") != "RUNNING":
        return None
    slots = job.get("slots") or []
    active = next(((index, slot) for index, slot in enumerate(slots, 1)
        if slot.get("status") == "AUTHORING"), None)
    if not active:
        return None
    index, slot = active
    activity = job.get("activity") or []
    event = activity[-1] if activity else {}
    phase = event.get("role") if event.get("slot_id") == slot.get("slot_id") else "author"
    label = {"author": "正在编写题目", "solver": "正在独立盲解",
        "reviewer": "正在检查题目"}.get(phase)
    return f"{label}：第 {index}/{len(slots)} 组（{slot_leaf_count(slot)} 道题）。" if label else None


def generation_diagnostics(job):
    from services.api.job_attempts import run_record_key
    if job.get("status") not in {"RECONCILING", "FAILED", "PARTIAL_FAILED"}:
        return {}
    slot = next((item for item in reversed(job.get("slots") or []) if item.get("failure")), None)
    if not slot:
        return {}
    failure, result = slot["failure"], {}
    code = failure.get("code")
    if isinstance(code, str) and re.fullmatch(r"[A-Z][A-Za-z0-9._:-]{0,159}", code):
        result["error_code"] = code
    phase = failure.get("phase")
    attempt = slot.get("repair_attempt", 0)
    key = run_record_key(slot, phase, attempt) if phase in {"author", "solver", "reviewer"} else None
    refs = (job.get("run_refs") or {}).get(slot.get("slot_id"), {})
    run_id = (refs.get(key) or {}).get("run_id")
    if isinstance(run_id, str) and re.fullmatch(r"run_[A-Za-z0-9_-]{1,150}", run_id):
        result["run_id"] = run_id
    return result
