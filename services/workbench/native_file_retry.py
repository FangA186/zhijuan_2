"""Explicit local-only file rebuild from a completed immutable student job."""
import copy
import json
from services.api.repositories import PostgresJobRepository
from services.exam.generation_mode import validate_job_mode
from .repository import WorkbenchRepository
from .generation_retry_repository import assert_retry_frozen


def file_retry_fields(job, state):
    from .debug_events import debug_event_fields
    return {**_file_retry_fields(job, state), **debug_event_fields(job)}


def _file_retry_fields(job, state):
    workflow = state.get('workflow') or {}
    report = workflow.get('render_fit_report') or {}
    rebuildable = ((workflow.get('stage') == 'failed' and workflow.get('failed_stage') == 'rendering')
        or (workflow.get('stage') == 'completed' and report.get('status') == 'REVIEW'
            and report.get('accepted') is False))
    if (not job or job.get('job_kind') or job.get('status') != 'COMPLETED'
            or job.get('generation_mode') != 'student_only'
            or (job.get('reference_layout_snapshot') or {}).get('mode') not in {'native','pdf_components'}
            or not rebuildable
            or workflow.get('generation_job_id') != job.get('job_id')): return {}
    return {'generation_file_retry': {'eligible': True, 'generation_job_id': job['job_id'],
        'reason': '题目已保存，只重建原版式Word/PDF，不调用模型。'}}


def retry_native_files(session_id, version, key, job_id, *, repository=None):
    repo = repository or PostgresJobRepository()
    session = WorkbenchRepository(repo).get(session_id)
    if not session: raise ValueError('会话不存在')
    workflow = session['state'].get('workflow') or {}
    if workflow.get('render_retry_key') == key and workflow.get('generation_job_id') == job_id: return
    job = repo.get_by_job_id(job_id)
    if (not job or session['version'] != version or job.get('workbench_session_id') != session_id
            or session['exam_id'] != job.get('exam_id') or validate_job_mode(job) != 'student_only'
            or not file_retry_fields(job, session['state'])): raise ValueError('当前任务不能只重建文件，请刷新核对')
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for lock in (job['exam_id'], 'workbench:' + session_id):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                           (session_id,)).fetchone()
        current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR SHARE',
                               (job['exam_id'],)).fetchone()
        if not row or row[0] != version or row[1] != session['state'] or not current or current[0] != job:
            raise ValueError('会话或题目任务已变化')
        assert_retry_frozen(conn, session, job)
        state = copy.deepcopy(session['state'])
        state['workflow'].update(stage='rendering', render_retry_key=key,
            summary='正在从已保存题目生成原版式Word/PDF；没有重新调用模型。')
        for field in ('failed_stage', 'failure_reason', 'render_fit_report'):
            state['workflow'].pop(field, None)
        state['task'] = {'id': job_id, 'status': 'RUNNING', 'stage': 'rendering', 'progress': None}
        conn.execute("UPDATE workbench_files SET file=jsonb_set(file,'{status}','\"STALE\"'::jsonb) "
                     "WHERE session_id=%s AND file->>'kind'='generated' AND file->>'job_id'=%s",
                     (session_id, job_id))
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() '
                     'WHERE session_id=%s AND version=%s', (json.dumps(state), session_id, version))
