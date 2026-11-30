"""Atomic explicit semantic retry admission with frozen-source and job CAS."""
import copy
import json
from .native_template_workflow import freeze_native
from .semantic_retry_evidence import blocking_semantic_jobs, abandoned_semantic_job
from .workflow_policy import workflow_busy


def validate_retry_state(job, previous, version, state, revision, bundle, evidence):
    if (not bundle or not bundle.get('complete') or bundle.get('errors')
            or version != job['workbench_target_version'] or previous.get('version') is None
            or previous.get('workbench_session_version') != version
            or (state.get('task') or {}).get('id') != previous['job_id']
            or previous.get('workbench_session_id') != job['workbench_session_id']
            or previous.get('template_id') != job['template_id'] or previous.get('status') != 'RECONCILING'
            or previous.get('superseded_by') or previous.get('stop_requested')
            or revision != previous.get('source_revision') or revision != job['source_revision']
            or evidence.get('run_id') != previous.get('hermes_run_id')
            or evidence.get('semantic_frozen') != previous.get('semantic_frozen')
            or freeze_native(state['native_template'], state['structure'], bundle) != previous['semantic_frozen']
            or freeze_native(job['semantic_original_native'], job['semantic_original_structure'], bundle)
                != job['semantic_frozen'] or workflow_busy(state)):
        raise ValueError('重新尝试期间会话、原件或旧任务已变化')


def admit_semantic_retry(jobs, job, previous, original_state, evidence):
    with jobs.psycopg.connect(jobs.dsn) as conn, conn.transaction():
        for lock in ('parse-template:' + job['template_id'], 'parse:' + job['request_key'],
                     'workbench:' + job['workbench_session_id']):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'request_key'=%s FOR UPDATE",
                             (job['request_key'],)).fetchone()
        if prior:
            if prior[0].get('request_hash') != job['request_hash']:
                raise ValueError('Idempotency-Key 冲突')
            return prior[0]
        session = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                               (job['workbench_session_id'],)).fetchone()
        source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
                              'WHERE template_id=%s FOR UPDATE', (job['template_id'],)).fetchone()
        rows = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'template_id'=%s FOR UPDATE",
                            (job['template_id'],)).fetchall()
        previous_rows = [r[0] for r in rows if r[0].get('job_id') == previous['job_id']]
        if (not session or not source or session[1] != original_state
                or previous_rows != [previous]):
            raise ValueError('重新尝试期间会话、原件或任务版本已变化')
        validate_retry_state(job, previous, session[0], session[1], source[0], source[1], evidence)
        if blocking_semantic_jobs([r[0] for r in rows], except_job_id=previous['job_id']):
            raise ValueError('该原件还有其他活动或结果未知的任务')
        abandoned = copy.deepcopy(previous)
        abandoned.update(stop_requested=True, superseded_by=job['job_id'],
            semantic_abandonment_evidence=evidence, cost_reconciliation='pending_unknown',
            reconcile_auto_poll=False, next_reconcile_at=None, version=previous['version'] + 1,
            updated_at=job['created_at'])
        if not abandoned_semantic_job(abandoned, [abandoned, job]):
            raise ValueError('缺少完整受信业务放弃证据')
        cursor = conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s '
                              "AND (snapshot->>'version')::int=%s", (json.dumps(abandoned),
                              previous['exam_id'], previous['version']))
        if cursor.rowcount != 1:
            raise ValueError('旧任务版本已变化，未创建新调用')
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)',
                     (job['exam_id'], json.dumps(job)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') "
                     'ON CONFLICT DO NOTHING', (job['job_id'],))
        state = copy.deepcopy(session[1])
        state['task'] = {'id': job['job_id'], 'status': 'QUEUED', 'stage': 'queued', 'progress': 0}
        message = {'id': job['workbench_message_id'], 'role': 'user',
            'text': '放弃旧语义校正业务结果并授权新的校正调用；旧费用仍待核对。',
            'created_at': job['created_at'], 'execution': {'status': 'PENDING',
                'summary': '旧原生运行已明确失败；费用待核对，正在新建独立语义校正。', 'version': session[0]}}
        conn.execute('INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) '
            'VALUES (%s,%s,%s,%s,%s::jsonb)', (job['workbench_message_id'], job['workbench_session_id'],
            session[0], job['request_hash'], json.dumps(message, ensure_ascii=False)))
        cursor = conn.execute('UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() '
                     'WHERE session_id=%s AND version=%s',
                     (json.dumps(state), job['workbench_session_id'], session[0]))
        if cursor.rowcount != 1:
            raise ValueError('会话版本已变化，未创建新调用')
    return job
