"""Persist a throttled, content-free progress projection for one structure task."""
from __future__ import annotations

from datetime import datetime, timezone
import os
import time
import re

MESSAGES = {
    "preprocessing": "正在检查参考卷页面",
    "parsing": "正在解析参考卷结构",
    "validating": "正在校验结构与分值",
    "rendering": "正在生成空白模板",
    "reconciling": "解析结果尚未确认，正在等待只读核对",
    "done": "结构解析完成",
    "failed": "结构解析未能确认",
}
MAX_SAFE_INTEGER = 2**53 - 1


def _now():
    return datetime.now(timezone.utc).isoformat()


def _leaf_count(items):
    total = 0
    for item in items:
        children = item.get("children") or []
        total += _leaf_count(children) if children else 1
    return total


def validated_summary(structure):
    sections = structure.get("sections", [])
    questions = [question for section in sections for question in section.get("questions", [])]
    return {"section_count": len(sections), "question_count": _leaf_count(questions),
            "unresolved_count": len(structure.get("unresolved", [])) + len(structure.get("review_items", []))}


def _safe_time(value):
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
    except ValueError:
        return None


def public_structure_feedback(job):
    raw = job.get("feedback")
    if not isinstance(raw, dict):
        return None
    result = {}
    for name in ("started_at", "updated_at", "last_output_at"):
        if timestamp := _safe_time(raw.get(name)):
            result[name] = timestamp
    if raw.get("message") in MESSAGES.values():
        result["message"] = raw["message"]
    for name in ("source_pages", "received_chars", "section_count", "question_count", "unresolved_count"):
        value = raw.get(name)
        if isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_SAFE_INTEGER:
            result[name] = value
    events = raw.get("events")
    if isinstance(events, list):
        safe_events = []
        for event in events[-8:]:
            if not isinstance(event, dict) or event.get("stage") not in MESSAGES:
                continue
            at = _safe_time(event.get("at"))
            if at and event.get("message") == MESSAGES[event["stage"]]:
                safe_events.append({"at": at, "stage": event["stage"], "message": event["message"]})
        if safe_events:
            result["events"] = safe_events
    from services.agent_runtime.dsh.provider_feedback import safe_retry
    upstream = safe_retry(raw.get('upstream'))
    if upstream:
        result['upstream'] = upstream
    return result or None


from .structure_error_codes import safe_structure_error


def project_template_task(job, task_id):
    if job.get("job_id") != task_id or job.get("job_kind") != "template_parse":
        return None
    status = job.get("status") if job.get("status") in {
        "QUEUED", "RUNNING", "RECONCILING", "COMPLETED", "FAILED", "CANCELLED"} else "RECONCILING"
    stage = job.get("stage") if job.get("stage") in {
        "queued", "preprocessing", "parsing", "validating", "rendering", "reconciling", "done", "failed"} else "unknown"
    if job.get("status") not in {"QUEUED", "RUNNING", "RECONCILING", "COMPLETED", "FAILED", "CANCELLED"}:
        stage = "reconciling"
    code = safe_structure_error(job)
    from .structure_failure import structure_failure
    failure = structure_failure(job, code)
    run_id = job.get("hermes_run_id")
    return {"id": task_id, "kind": "template_parse",
        **({"file_parser": job["file_parser"]} if job.get("file_parser") in {"mineru-4.0.12","legacy"}
           and not job.get('repair_attempt') and not job.get('semantic_rebind') else {}), "status": status, "stage": stage,
        "message_id": job.get("workbench_message_id") if isinstance(job.get("workbench_message_id"), str)
            and re.fullmatch(r"(?:upload:)?[A-Za-z0-9_-]{1,100}", job["workbench_message_id"]) else None,
        **{key: _safe_time(job.get(key)) for key in ("created_at", "started_at", "deadline_utc")},
        "version": job.get("version"), "updated_at": _safe_time(job.get("updated_at")),
        "progress": 100 if status == "COMPLETED" else None, "error": failure["summary"] + " " + failure["action"] if failure else None,
        "failure": failure,
        "error_code": code,
        "run_id": run_id if isinstance(run_id, str) and re.fullmatch(r"run_[A-Za-z0-9_-]{8,96}", run_id) else None,
        "feedback": public_structure_feedback(job)}


class StructureFeedback:
    def __init__(self, job, save):
        self.job_id = job["job_id"]
        self.task_ref = f"workbench-structure-{self.job_id}"
        self.run_id = None
        self.save = save
        self.last_write = 0.0
        self.last_saved_chars = 0
        self.value = {"started_at": job.get("started_at") or _now(), "updated_at": _now(),
            "message": MESSAGES["preprocessing"], "received_chars": 0, "events": []}
        self.stage("preprocessing", force=True)

    @classmethod
    def resume(cls, job, save):
        self = cls.__new__(cls)
        self.job_id = job["job_id"]
        self.task_ref = f"workbench-structure-{self.job_id}"
        self.run_id = job.get("hermes_run_id")
        self.save = save
        self.last_write = time.monotonic()
        self.value = public_structure_feedback(job) or {}
        self.value.setdefault("started_at", job.get("started_at") or _now())
        self.value.setdefault("received_chars", 0)
        self.value.setdefault("events", [])
        self.last_saved_chars = self.value["received_chars"]
        return self

    def stage(self, name, *, source_pages=None, counts=None, force=True):
        if name not in MESSAGES:
            raise ValueError("unsupported structure feedback stage")
        self.value["message"] = MESSAGES[name]
        if isinstance(source_pages, int) and not isinstance(source_pages, bool) and source_pages >= 0:
            self.value["source_pages"] = source_pages
        if counts:
            self.value.update(counts)
        events = self.value["events"]
        if not events or events[-1]["stage"] != name:
            events.append({"at": _now(), "stage": name, "message": MESSAGES[name]})
            del events[:-8]
        self.flush(force=force)

    def admitted(self, run_id):
        if not isinstance(run_id, str) or not run_id.startswith("run_") or len(run_id) > 100:
            return False
        self.run_id = run_id
        self.stage("parsing")
        return True

    def activity(self, event):
        if (not isinstance(event, dict) or event.get("task_ref") != self.task_ref
                or event.get("run_id") != self.run_id
                or event.get("session_id", self.task_ref) != self.task_ref):
            return
        data = event.get("data")
        if isinstance(data, dict) and data.get('event') == 'provider.retry':
            from services.agent_runtime.dsh.provider_feedback import safe_retry
            retry = safe_retry(data)
            if retry:
                self.value['upstream'] = retry
                self.flush(force=True)
            return
        if isinstance(data, dict) and data.get("event") == "debug.raw" \
                and os.getenv("ZHIJUAN_DEBUG_RAW_EVENTS") == "1":
            kept = list(self.value.get("debug_events") or [])
            kept.append(data)
            self.value["debug_events"] = kept[-40:]
            return
        if not isinstance(data, dict) or data.get("event") != "message.delta":
            return
        delta = data.get("delta")
        if not isinstance(delta, str) or not delta:
            return
        if os.getenv("ZHIJUAN_DEBUG_RAW_TEXT") == "1":
            kept = str(self.value.get("debug_text") or "") + delta
            self.value["debug_text"] = kept[-2_000_000:]
            self.value["debug_text_chars"] = len(kept)
        self.value["received_chars"] = min(MAX_SAFE_INTEGER, self.value["received_chars"] + len(delta))
        self.value["last_output_at"] = _now()
        if (self.value["received_chars"] - self.last_saved_chars >= 256
                or time.monotonic() - self.last_write >= 1.0):
            self.flush(force=True)

    def flush(self, *, force=False):
        if not force:
            return
        self.value["updated_at"] = _now()
        self.save({"feedback": {**self.value, "events": list(self.value["events"])}})
        self.last_write = time.monotonic()
        self.last_saved_chars = self.value["received_chars"]
