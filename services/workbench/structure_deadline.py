"""Bound one parser phase by worker start and the originally admitted deadline."""
from datetime import datetime, timezone
from services.template_documents.jobs import deadline_for_calls

LOCAL_EXPIRY = 'HERMES_DEADLINE_EXPIRED_BEFORE_ADMISSION'


class LocalAdmissionExpired(ValueError):
    pass


def phase_deadline(job, now=None):
    if job.get('semantic_rebind'):
        return job['deadline_utc']
    now = now or datetime.now(timezone.utc)
    started = datetime.fromisoformat(job['started_at'].replace('Z', '+00:00'))
    original = datetime.fromisoformat(job['deadline_utc'].replace('Z', '+00:00'))
    if started.tzinfo is None or original.tzinfo is None:
        raise ValueError('结构解析期限缺少时区；未调用模型')
    bound = min(original, datetime.fromisoformat(deadline_for_calls(started.isoformat(), 1)))
    if now >= bound:
        raise LocalAdmissionExpired('任务等待或准备期间已超过解析期限；未发送模型请求，请显式重新尝试')
    return bound.isoformat()
