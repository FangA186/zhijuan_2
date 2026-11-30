"""Durable admission and guarded adoption for initial native binding only."""
import copy
import hashlib
import json
from datetime import datetime, timezone
from .plan_resume_guard import digest


def assert_frozen(conn, job, *, task_required=True):
    session = conn.execute('SELECT version,snapshot,exam_id FROM workbench_sessions '
        'WHERE session_id=%s FOR UPDATE', (job['workbench_session_id'],)).fetchone()
    source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
        'WHERE template_id=%s FOR SHARE', (job['template_id'],)).fetchone()
    draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s FOR SHARE',
        (session[2] if session else '',)).fetchone()
    if (not session or session[0] != job['workbench_session_version'] or session[1].get('native_template')
            or session[1].get('structure') != job['native_frozen_structure']
            or session[1].get('workflow') != job['native_frozen_workflow']
            or (task_required and (session[1].get('task') or {}).get('id') != job['job_id'])
            or not source or source[0] != job['source_revision']
            or digest(source[1]) != job['native_source_bundle_hash']
            or (draft[0] if draft else None) != job['native_frozen_draft']):
        raise ValueError('原件、结构、规格、蓝图或当前任务已变化')
    from .native_template_workflow import native_source
    if hashlib.sha256(native_source(source[1])).hexdigest() != job['original_sha256']:
        raise ValueError('原始DOCX身份已变化')
    return session, source[1]


def admit_native_binding(repo, session, source, job):
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for key in ('parse-template:' + job['template_id'], 'parse:' + job['request_key'],
                    'workbench:' + session['session_id']):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (key,))
        prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'request_key'=%s FOR UPDATE",
                             (job['request_key'],)).fetchone()
        if prior:
            if prior[0].get('request_hash') != job['request_hash']:
                raise ValueError('Idempotency-Key冲突')
            return prior[0]
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                           (session['session_id'],)).fetchone()
        src = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
                           'WHERE template_id=%s FOR SHARE', (job['template_id'],)).fetchone()
        draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s FOR SHARE',
                             (session['exam_id'],)).fetchone()
        if (not row or row[0] != session['version'] or row[1] != session['state']
                or not src or src != source or (draft[0] if draft else None) != job['native_frozen_draft']):
            raise ValueError('会话、规格或来源已变化')
        history = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'template_id'=%s FOR UPDATE",
                               (job['template_id'],)).fetchall()
        if any(r[0].get('status') not in {'COMPLETED', 'FAILED', 'CANCELLED'} for r in history):
            raise ValueError('原件已有活动或未知任务；只能核对，不会再次调用')
        current_task = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
            ((row[1].get('task') or {}).get('id'),)).fetchone()
        if (current_task and current_task[0].get('job_id') != job['job_id']
                and current_task[0].get('status') not in {'COMPLETED', 'FAILED', 'CANCELLED', 'PARTIAL_FAILED'}):
            raise ValueError('当前会话任务仍在执行或结果未知')
        from .native_binding_retry import same_binding_context, select_feedback_source
        previous = [r[0] for r in history if r[0].get('native_bootstrap') and same_binding_context(r[0], job)]
        if previous:
            from .native_binding_retry import retry_feedback
            job['native_binding_feedback'] = retry_feedback(select_feedback_source(previous), job)
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)',
                     (job['exam_id'], json.dumps(job)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1')",
                     (job['job_id'],))
        state = copy.deepcopy(row[1])
        state['structure_binding_stage'] = {'status': 'PENDING', 'template_id': job['template_id'],
            'structure_version': job['native_frozen_structure']['version']}
        state['task'] = {'id': job['job_id'], 'status': 'QUEUED', 'stage': 'queued', 'progress': None}
        message = {'id': job['workbench_message_id'], 'role': 'user', 'text': ('重新校验已保存的版式绑定（不调用模型）' if job.get('native_local_revalidation')
                else '授权初次绑定原版式（一次模型调用）'),
            'created_at': job['created_at'], 'execution': {'status': 'PENDING', 'summary': '保留原结构与蓝图，正在初次绑定原版式。'}}
        conn.execute('INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) '
            'VALUES (%s,%s,%s,%s,%s::jsonb)', (message['id'], session['session_id'], session['version'],
                                            job['request_hash'], json.dumps(message)))
        cursor = conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() '
            'WHERE session_id=%s AND version=%s', (json.dumps(state), session['session_id'], session['version']))
        if cursor.rowcount != 1:
            raise ValueError('会话版本已变化')
    return job


def check_native_binding(repo, job):
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        return assert_frozen(conn, job)[1]


def save_native_binding(repo, job, native):
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',
                     ('workbench:' + job['workbench_session_id'],))
        current = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                               (job['job_id'],)).fetchone()
        if not current or current[0] != job or job.get('stop_requested') or job['status'] not in {'RUNNING', 'RECONCILING'}:
            raise ValueError('绑定任务版本已变化')
        session, _ = assert_frozen(conn, job)
        now = datetime.now(timezone.utc).isoformat()
        updated = {**job, 'status': 'COMPLETED', 'stage': 'done', 'version': job['version']+1,
                   'updated_at': now, 'native_record_sha256': digest(native), 'error_code': None}
        state = copy.deepcopy(session[1])
        state['native_template'] = native
        state['structure_binding_stage'] = {'status': 'VALIDATED', 'template_id': job['template_id'],
            'structure_version': job['native_frozen_structure']['version']}
        state['task'] = {'id': job['job_id'], 'status': 'COMPLETED', 'stage': 'done', 'progress': 100}
        cursor = conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s '
            "AND (snapshot->>'version')::int=%s", (json.dumps(updated), job['exam_id'], job['version']))
        if cursor.rowcount != 1: raise ValueError('绑定版本冲突')
        cursor = conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() '
            'WHERE session_id=%s AND version=%s', (json.dumps(state), job['workbench_session_id'], session[0]))
        if cursor.rowcount != 1: raise ValueError('会话版本冲突')
        conn.execute("UPDATE workbench_messages SET message=jsonb_set(message,'{execution}',%s::jsonb) "
            'WHERE session_id=%s AND message_id=%s',
            (json.dumps({'status': 'APPLIED', 'summary': '原版式初次绑定完成；原结构、规格与已完成蓝图保持不变。'}),
             job['workbench_session_id'], job['workbench_message_id']))
    return updated


def sync_native_failure(repo, job):
    """Project only this exact failed task; never fail a newer session task."""
    if job.get('status') != 'FAILED':
        return
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                           (job['job_id'],)).fetchone()
        if not row or row[0] != job:
            return
        try:
            session, _ = assert_frozen(conn, job)
        except ValueError:
            return
        state = copy.deepcopy(session[1])
        state['structure_binding_stage'] = {'status': 'FAILED', 'template_id': job['template_id'],
            'structure_version': job['native_frozen_structure']['version'], 'error_code': job.get('error_code')}
        state['task'] = {'id': job['job_id'], 'status': 'FAILED', 'stage': 'failed',
                         'progress': None, 'error_code': job.get('error_code')}
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() '
            'WHERE session_id=%s AND version=%s',
            (json.dumps(state), job['workbench_session_id'], session[0]))
        conn.execute("UPDATE workbench_messages SET message=jsonb_set(message,'{execution}',%s::jsonb) "
            'WHERE session_id=%s AND message_id=%s',
            (json.dumps({'status': 'REJECTED', 'summary': '原版式绑定未通过；原结构与蓝图保持，未自动重发。'}),
             job['workbench_session_id'], job['workbench_message_id']))
