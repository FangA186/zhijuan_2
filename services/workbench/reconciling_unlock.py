"""Safe settlement and expired-session archival for RECONCILING jobs."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timedelta, timezone

from services.workbench.repository import WorkbenchConflict

ARCHIVABLE_KINDS = {
    'material_understanding', 'draft_generation', 'draft_paper_operation',
    'draft_operation', 'draft_review', 'draft_layout',
    'draft_style_advice', 'draft_artifact', 'draft_artifacts',
}


def _parse_iso(raw) -> datetime | None:
    if not raw or not isinstance(raw, str):
        return None
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else None


def job_expired(job: dict, now_utc: datetime | None = None) -> bool:
    """True only when a job's explicit deadline or 30m grace window has elapsed."""
    current = now_utc or datetime.now(timezone.utc)
    deadline = _parse_iso(job.get('deadline_utc') or (job.get('active_request') or {}).get('deadline'))
    if deadline is not None:
        return deadline <= current
    base = _parse_iso(job.get('updated_at') or job.get('created_at'))
    if base is not None:
        return (base + timedelta(minutes=30)) <= current
    return False


def can_archive_reconciling(state: dict, active: list[dict], now_utc: datetime | None = None) -> bool:
    """Allow teacher archival unlock only for a single expired RECONCILING task."""
    if len(active) != 1:
        return False
    job = active[0]
    jid = job.get('job_id')
    if not (jid and job.get('status') == 'RECONCILING'
            and job.get('job_kind') in ARCHIVABLE_KINDS
            and (state.get('task') or {}).get('id') == jid):
        return False
    return job_expired(job, now_utc)


def archive_reconciling(conn, state: dict, active: list[dict], policy: dict) -> None:
    """Keep the old RECONCILING job fenced for audit while unlocking the session."""
    if not policy.get('can_archive_reconciling'):
        raise WorkbenchConflict('当前待核对任务尚未超时或无法归档解锁，请先重新读取状态。')
    job = copy.deepcopy(active[0])
    now_iso = datetime.now(timezone.utc).isoformat()
    job['archived_by_session'] = True
    job['archived_at'] = now_iso
    job['version'] = int(job.get('version') or 1) + 1
    job['updated_at'] = now_iso
    conn.execute(
        "UPDATE generation_jobs SET snapshot=%s::jsonb WHERE snapshot->>'job_id'=%s",
        (json.dumps(job, ensure_ascii=False), job['job_id']),
    )
    state.setdefault('archived_reconciling_jobs', []).append({
        'job_id': job['job_id'], 'job_kind': job.get('job_kind'), 'archived_at': now_iso,
    })
    state.pop('task', None)
    state.pop('interruption', None)
    if job.get('job_kind') == 'material_understanding':
        from services.material_understanding.storage import pending
        state['material_understanding'] = pending()
    if job.get('job_kind') == 'draft_layout' and state.get('draft_layout_job_id') == job['job_id']:
        state.pop('draft_layout_job_id', None)
    if isinstance(state.get('draft_first'), dict) and state['draft_first'].get('job_id') == job['job_id']:
        df = dict(state['draft_first'])
        df['job_status'] = 'ARCHIVED'
        df['status'] = 'EDITABLE_DRAFT' if (df.get('content_revision') or 0) > 0 else 'EMPTY'
        state['draft_first'] = df
    setup = state.get('draft_setup')
    if isinstance(setup, dict) and isinstance(setup.get('advice'), dict) and setup['advice'].get('job_id') == job['job_id']:
        setup.pop('advice', None)
    if (state.get('workflow') or {}).get('stage') in {'interrupted', 'reconciling'}:
        state['workflow'] = {**state['workflow'], 'stage': 'specification', 'summary': ''}


def reconcile_non_interrupted_job(service, session_id: str, current: dict, receipts: list[dict]) -> bool:
    """Settle a non-interrupted RECONCILING job to FAILED when terminal receipts exist."""
    if current.get('control_interrupt') or current.get('archived_by_session'):
        return False
    now_iso = datetime.now(timezone.utc).isoformat()
    with service.repo.psycopg.connect(service.repo.dsn) as conn, conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:' + session_id,))
        row = conn.execute(
            "SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
            (current['job_id'],),
        ).fetchone()
        if not row:
            return False
        latest = copy.deepcopy(row[0])
        if (latest.get('status') != 'RECONCILING' or latest.get('version') != current['version']
                or latest.get('control_interrupt') or latest.get('archived_by_session')):
            return False
        latest.update(
            status='FAILED', stage='failed',
            error='原运行已结束但结果未入库，请重新读取后决定是否重试',
            reconcile_receipts=receipts,
            version=int(latest.get('version') or 1) + 1,
            updated_at=now_iso,
        )
        conn.execute(
            "UPDATE generation_jobs SET snapshot=%s::jsonb WHERE snapshot->>'job_id'=%s",
            (json.dumps(latest, ensure_ascii=False), latest['job_id']),
        )
        srow = conn.execute(
            'SELECT snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE', (session_id,)
        ).fetchone()
        if not srow:
            return True
        state = copy.deepcopy(srow[0])
        if (state.get('task') or {}).get('id') == latest['job_id']:
            state['task'] = {**state['task'], 'status': 'FAILED', 'stage': 'failed'}
        if latest.get('job_kind') == 'material_understanding' and (state.get('material_understanding') or {}).get('id') == latest['job_id']:
            state['material_understanding'] = {
                **state['material_understanding'],
                'status': 'FAILED',
                'error': {'code': 'RECONCILE_SETTLED_FAILED', 'message': '原运行已结束但结果未入库，可重试或手动继续。', 'retryable': True},
            }
        if isinstance(state.get('draft_first'), dict) and state['draft_first'].get('job_id') == latest['job_id']:
            df = dict(state['draft_first'])
            df['job_status'] = 'FAILED'
            df['error'] = latest['error']
            df['status'] = 'EDITABLE_DRAFT' if (df.get('content_revision') or 0) > 0 else 'FAILED'
            state['draft_first'] = df
        if latest.get('job_kind') == 'draft_paper_operation' and conn.execute("SELECT to_regclass('draft_first_operations')").fetchone()[0]:
            conn.execute(
                "UPDATE draft_first_operations SET status='FAILED',updated_at=now() "
                "WHERE operation_id=%s AND status IN ('QUEUED','RUNNING','RECONCILING')",
                (latest['job_id'],),
            )
        conn.execute(
            'UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s',
            (json.dumps(state, ensure_ascii=False), session_id),
        )
        return True
