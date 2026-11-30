"""Teacher listening-audio transport; synthesis runs only on explicit teacher request."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Header, HTTPException

from services.api.routes.exam_activity_routes import local_teacher
from services.workbench.execution_runtime import require_background
from services.workbench.repository import WorkbenchConflict
from services.workbench.snapshot import snapshot as _snapshot

router = APIRouter(prefix="/v1/workbench", dependencies=[Depends(local_teacher)])


from .workbench_request_models import ListeningAudioRequest


@router.post("/sessions/{session_id}/listening-audio")
def request_listening_audio(session_id: str, body: ListeningAudioRequest,
                            idempotency_key: str | None = Header(None, alias="Idempotency-Key")):
    if not idempotency_key or len(idempotency_key) > 200:
        raise HTTPException(422, "Idempotency-Key 必填且最多200字符")
    require_background(session_id, idempotency_key, "listening_audio")
    from services.listening_tts.admission import admit_audio
    from services.listening_tts.assembly import AudioAdmissionError
    try:
        admit_audio(session_id, body.target_version,
                    generation_job_id=body.generation_job_id, rate_profile=body.rate_profile,
                    voices=body.voices, narration=body.narration, rates=body.rates,
                    include_trial_dialog=body.include_trial_dialog,
                    item_first_repeat=body.item_first_repeat,
                    read_counts=body.read_counts, item_texts=body.item_texts,
                    request_key=idempotency_key)
    except WorkbenchConflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except AudioAdmissionError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _snapshot(session_id)


@router.get("/sessions/{session_id}/listening-audio")
def listening_audio_status(session_id: str):
    value = _snapshot(session_id).get("listening_audio")
    if value is None:
        raise HTTPException(404, "当前工作会话没有听力音频")
    return value
