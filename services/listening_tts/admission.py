"""Server-side admission of a teacher listening-audio request."""
from __future__ import annotations

from services.exam.listening_policy import DEFAULT_READ_COUNT
from .assembly import AudioAdmissionError, parts_for_job
from .jobs import ListeningAudioRepository
from .narration import normalize_narration
from .options import normalize_options

MAX_PARTS = 30


def reading_configs(spec):
    config = (spec or {}).get("listening_config") or {}
    result = {}
    for genre, default in DEFAULT_READ_COUNT.items():
        value = config.get(f"{genre}_read_count")
        result[f"{genre}_read_count"] = value if type(value) is int and 1 <= value <= 3 else default
    return result


def _section_orders(parts):
    orders = []
    for part in parts:
        for index, section in enumerate((part.get("script") or {}).get("sections") or []):
            if isinstance(section, dict):
                order = section.get("order", index + 1)
                if type(order) is int and order not in orders:
                    orders.append(order)
    return orders


def _dims(session):
    selection = (session.get("state") or {}).get("curriculum_selection") or {}
    for book in selection.get("textbooks") or []:
        dims = book.get("dims") or {}
        return {"grade": (dims.get("zxxnj") or {}).get("name") or "",
                "subject": (dims.get("zxxxk") or {}).get("name") or ""}
    return {}


def admit_audio(session_id, expected_version, *, generation_job_id, rate_profile, voices,
                narration, request_key, rates=None, include_trial_dialog=False,
                item_first_repeat=False, read_counts=None, item_texts=None, repository=None):
    from services.api.repositories import PostgresJobRepository
    from services.workbench.repository import WorkbenchRepository
    repo = repository or ListeningAudioRepository()
    jobs = repo.jobs if isinstance(repo, ListeningAudioRepository) else PostgresJobRepository()
    session = WorkbenchRepository(jobs).get(session_id)
    if not session:
        raise AudioAdmissionError("工作会话不存在")
    job = jobs.get_by_job_id(generation_job_id)
    if not job or job.get("status") != "COMPLETED":
        raise AudioAdmissionError("试卷尚未生成完成，不能合成听力音频")
    if job.get("job_kind") == "draft_generation":
        if (session["state"].get("draft_setup") or {}).get("generation_job_id") != generation_job_id:
            raise AudioAdmissionError("听力音频只能基于当前已生成试卷合成")
    parts, spec = parts_for_job(jobs, session_id, session, job)
    if not parts:
        raise AudioAdmissionError("本次生成没有听力题，无法合成听力音频")
    if len(parts) > MAX_PARTS:
        raise AudioAdmissionError("听力题数量超过单个音频上限")
    if any(not isinstance(part.get("script"), dict) for part in parts):
        raise AudioAdmissionError("存在旧版纯文本听力稿，需重新生成结构化听力稿后再合成")
    orders = _section_orders(parts)
    raw_options = {"rate_profile": rate_profile, "voices": voices}
    if rates:
        raw_options["rates"] = rates
    if include_trial_dialog:
        raw_options["include_trial_dialog"] = True
    if item_first_repeat:
        raw_options["item_first_repeat"] = True
    raw_narration = dict(narration or {})
    if read_counts and "read_counts" not in raw_narration:
        raw_narration["read_counts"] = read_counts
    if item_texts and "item_texts" not in raw_narration:
        raw_narration["item_texts"] = item_texts
    try:
        options = normalize_options(raw_options)
        narration_value = normalize_narration(raw_narration, orders)
    except ValueError as exc:
        raise AudioAdmissionError(str(exc)) from exc
    read_config = reading_configs(spec)
    read_config["section_orders"] = orders
    dims = _dims(session)
    meta = {"title": spec.get("title") or session.get("title") or "",
            "grade_label": spec.get("grade_label") or dims.get("grade") or "",
            "subject_label": spec.get("subject_label") or dims.get("subject") or "",
            "exam_name": spec.get("title") or ""}
    return repo.admit(session_id, expected_version, generation_job_id=generation_job_id,
                      options=options, narration=narration_value, spec_snapshot=spec,
                      read_config=read_config, meta=meta, request_key=request_key)
