"""Worker entry for teacher listening-audio jobs; never publishes partial audio."""
from __future__ import annotations

import tempfile

from .assembly import AudioAdmissionError, assemble
from .identity import content_key
from .jobs import JOB_KIND, ListeningAudioRepository
from .options import normalize_options
from .narration import normalize_narration


def _register(job, session, data):
    from services.workbench.generated_file_identity import generated_file_identity
    from .storage import save
    asset_id, sha = generated_file_identity(job["job_id"], "teacher_listening", "mp3", data)
    storage_key = f"{asset_id}.mp3"
    save(storage_key, data)
    name = "教师听力音频.mp3"
    return {"id": asset_id, "kind": "generated", "name": name, "version": 1, "status": "READY",
            "media_type": "audio/mpeg", "template_id": job["job_id"], "job_id": job["job_id"],
            "exam_id": session.get("exam_id"), "session_id": job["session_id"],
            "audience": "teacher_listening", "content_sha256": sha, "storage_key": storage_key,
            "download_url": f"/v1/workbench/sessions/{job['session_id']}/files/{asset_id}"}


def run_listening_audio(job_id, repository=None):
    from services.api.repositories import PostgresJobRepository
    jobs = repository or PostgresJobRepository()
    job = jobs.get_by_job_id(job_id)
    if not job or job.get("job_kind") != JOB_KIND or job.get("status") != "QUEUED":
        return False
    repo = ListeningAudioRepository(jobs)
    job = repo.start(job)
    if not job:
        return False
    try:
        generation = jobs.get_by_job_id(job["generation_job_id"])
        if not generation or generation.get("status") != "COMPLETED":
            raise AudioAdmissionError("试卷尚未生成完成，不能合成听力音频")
        from services.workbench.repository import WorkbenchRepository
        session = WorkbenchRepository().get(job["session_id"])
        if not session:
            raise AudioAdmissionError("工作会话不存在")
        options = normalize_options(job.get("options"))
        narration = normalize_narration(job.get("narration"),
            (job.get("read_config") or {}).get("section_orders", []))
        with tempfile.TemporaryDirectory(prefix="listening-audio-") as workdir:
            data, report = assemble(session, generation, jobs=jobs, options=options, narration=narration,
                                    meta=job.get("meta") or {}, read_config=job.get("read_config") or {},
                                    workdir=workdir)
        file = _register(job, session, data)
        repo.finish(job, "COMPLETED", report=report, file=file)
        return True
    except AudioAdmissionError as exc:
        repo.finish(job, "FAILED", error=str(exc))
        return False
    except Exception as exc:  # unknown failures must not publish partial audio
        repo.finish(job, "FAILED", error="合成听力音频失败：" + str(exc)[:300])
        return False


def admitted_section_orders(parts):
    from services.exam.listening_policy import is_structured_script
    return sorted({int(section.get("order") or index + 1)
                   for part in parts for index, section in enumerate((part.get("script") or {}).get("sections") or [])
                   if is_structured_script(part.get("script"))})
