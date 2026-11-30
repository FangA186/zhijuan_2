"""Read-only background availability, separate from job/model execution status."""
import os
import threading
import time
from datetime import datetime, timezone
from fastapi import HTTPException
from services.api.health_probes import _probe_heartbeats, runtime_id, heartbeat_ttl_seconds, probe_timeout
from services.api.settings import settings

_cache = {}
_lock = threading.Lock()


def execution_runtime(*, fresh=False):
    key = (os.getenv('DATABASE_URL'), runtime_id(), heartbeat_ttl_seconds(), settings.deepseek_model_id)
    now = time.monotonic()
    with _lock:
        if not fresh and _cache.get('key') == key and now - _cache.get('at', 0) < 3:
            return dict(_cache['value'])
    try: probes = _probe_heartbeats(probe_timeout())
    except Exception: probes = {}
    reasons = [name.upper() + '_UNAVAILABLE' for name in ('worker', 'dispatcher')
        if not isinstance(probes.get(name), dict) or probes[name].get('ok') is not True]
    value = {'ready': not reasons, 'status': 'UNAVAILABLE' if reasons else 'READY',
        'reason_codes': reasons, 'checked_at': datetime.now(timezone.utc).isoformat(),
        'message': '后台执行服务不可用，尚不能开始新任务；现有文件和要求已保留。服务恢复后请重新读取状态。' if reasons else ''}
    with _lock: _cache.update(key=key, at=now, value=value)
    return dict(value)


def runtime_guidance(task, guidance, runtime):
    if not runtime['ready'] and task and task.get('status') in {'QUEUED', 'RUNNING', 'RECONCILING'}:
        guidance = dict(guidance or {})
        guidance['status_label'] = '后台服务不可用 · 未开始' if task['status'] == 'QUEUED' else '后台失联 · 结果待核对'
    return guidance


def _existing_request(session_id, key, kind):
    """A replay of an admitted identity is a read, even if background services are offline."""
    from services.api.repositories import PostgresJobRepository
    repo = PostgresJobRepository()
    with repo.psycopg.connect(repo.dsn) as conn:
        if kind == 'message':
            return bool(conn.execute('SELECT 1 FROM workbench_messages WHERE session_id=%s AND message_id=%s',
                (session_id, key)).fetchone())
        return bool(conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='template_parse' "
            "AND snapshot->>'workbench_session_id'=%s AND snapshot->>'request_key'=%s", (session_id, key)).fetchone())


def require_background(session_id, key, kind='upload'):
    runtime = execution_runtime(fresh=True)
    if runtime['ready']: return
    try: replay = bool(key) and _existing_request(session_id, key, kind)
    except Exception: replay = False
    if replay: return
    raise HTTPException(503, {'code': 'BACKGROUND_UNAVAILABLE', 'message': runtime['message'],
        'reason_codes': runtime['reason_codes']})
