"""Assemble ordered listening parts for a completed generation and render audio."""
from __future__ import annotations

from .compose import compose_audio
from .identity import options_identity
from .synth import EdgeSynth, TtsFailed, TtsUnavailable


class AudioAdmissionError(RuntimeError):
    """Audio cannot be requested or rendered under the current state."""


def collect_parts(rows, slot_by_id, job=None):
    """Ordered structured scripts for every listening slot of a legacy generation."""
    from services.exam.listening_policy import requires_listening_script
    parts = []
    for row in rows or []:
        slot = slot_by_id.get(row.get("slot_id")) if slot_by_id else None
        if not slot or not requires_listening_script(slot):
            continue
        script = (row.get("candidate") or {}).get("private", {}).get("listening_script")
        if not script and job and job.get("generation_mode") == "student_only":
            from services.exam.listening_material import script_for_job
            script = script_for_job(job, slot)
        parts.append({"order": int(slot.get("order") or 0), "slot_id": slot.get("slot_id"),
                      "section_title": slot.get("section_title") or "", "script": script})
    parts.sort(key=lambda part: part["order"])
    return parts


def draft_parts(jobs, session_id, job):
    """Draft-first papers carry one structured listening script per content revision."""
    revision = (job.get("result") or {}).get("content_revision")
    if type(revision) is not int or revision < 1:
        raise AudioAdmissionError("初稿内容版本无效，不能合成听力音频")
    from services.draft_first.repository import DraftRepository
    repo = DraftRepository(jobs)
    with repo.psycopg.connect(repo.dsn) as conn:
        document = repo._content(conn, session_id, revision)
    script = (document or {}).get("listening")
    if not script:
        raise AudioAdmissionError("本次生成没有听力朗读稿，无法合成听力音频")
    return [{"order": 1, "slot_id": "draft_listening", "section_title": "听力", "script": script}], \
        job.get("spec_snapshot") or (job.get("input") or {}).get("spec") or {}


def parts_for_job(jobs, session_id, session, job):
    if job.get("job_kind") == "draft_generation":
        return draft_parts(jobs, session_id, job)
    if job.get("workbench_session_id") not in (None, session_id):
        raise AudioAdmissionError("生成任务不属于当前工作会话")
    workflow_job_id = ((session or {}).get("state", {}).get("workflow") or {}).get("file_job_id")
    if workflow_job_id and workflow_job_id != job.get("job_id"):
        raise AudioAdmissionError("听力音频只能基于当前已生成试卷合成")
    slot_by_id = {slot["slot_id"]: slot for slot in job.get("slots") or []}
    return collect_parts(jobs.results(job["job_id"]), slot_by_id, job=job), \
        job.get("spec_snapshot") or {}


def assemble(session, job, *, jobs, options, narration, meta, read_config, workdir,
             synth=None, media=None):
    """Compose audio bytes for one session's completed generation."""
    parts, _spec = parts_for_job(jobs, job.get("session_id"), session, job)
    if not parts:
        raise AudioAdmissionError("本次生成没有听力题，无法合成听力音频")
    if synth is None:
        synth = EdgeSynth(options=options)
    if media is None:
        from .audio import LocalMedia
        media = LocalMedia()
    try:
        data, report = compose_audio(parts, options=options, narration=narration, meta=meta,
                                     read_config=read_config, workdir=workdir,
                                     synth=synth, media=media)
    except TtsUnavailable as exc:
        raise AudioAdmissionError(str(exc)) from exc
    except TtsFailed as exc:
        raise AudioAdmissionError(str(exc)) from exc
    report["script_slots"] = [part["slot_id"] for part in parts]
    report["options"] = options_identity(options)
    return data, report
