"""Separate queue expiry from the bounded execution window; never extend reconciliation."""
from datetime import datetime, timezone
from services.template_documents.jobs import deadline_for_calls
from .structure_deadline import LocalAdmissionExpired


def execution_window(job, now=None):
    now = now or datetime.now(timezone.utc)
    admission = datetime.fromisoformat(job['deadline_utc'].replace('Z', '+00:00'))
    if admission.tzinfo is None or now >= admission:
        raise LocalAdmissionExpired('绑定排队期限已过，未调用模型')
    return {'started_at': now.isoformat(), 'original_deadline_utc': job['deadline_utc'],
            'deadline_utc': deadline_for_calls(now.isoformat(), 1)}
