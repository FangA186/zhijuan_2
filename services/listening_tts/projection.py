"""Read-only projection of the teacher listening-audio state for the workbench snapshot."""
from __future__ import annotations

ACTIVE = {"QUEUED", "RUNNING"}


def project(state, jobs=None):
    value = (state or {}).get("listening_audio")
    if not isinstance(value, dict):
        return None
    result = {"status": value.get("status"), "job_id": value.get("job_id"),
              "updated_at": value.get("updated_at"), "file_id": value.get("file_id"),
              "media_type": value.get("media_type"), "duration_seconds": value.get("duration_seconds"),
              "error": value.get("error")}
    job_id = value.get("job_id")
    if job_id and jobs is not None:
        job = jobs.get_by_job_id(job_id)
        if isinstance(job, dict):
            result["status"] = job.get("status") or result["status"]
            result["stage"] = job.get("stage")
            result["report"] = {key: job.get("report", {}).get(key)
                                for key in ("speech_segments", "estimated_seconds", "bytes")
                                if isinstance(job.get("report"), dict)}
            if not value.get("file_id"):
                result["file_id"] = job.get("file_id")
            if job.get("status") in ACTIVE:
                result["active"] = True
    result["active"] = result.get("status") in ACTIVE
    return {key: item for key, item in result.items() if item is not None}
