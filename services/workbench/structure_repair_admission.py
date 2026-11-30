"""Atomic repair admission with ordinary parse outbox, source and session locks."""
import copy
import json

from .structure_repair import repair_eligibility


def admit_repair(jobs, job, parent):
    from .native_template_workflow import native_source
    import hashlib
    with jobs.psycopg.connect(jobs.dsn) as conn, conn.transaction():
        for lock in ('parse-template:' + job['template_id'], 'parse:' + job['request_key']):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'request_key'=%s FOR UPDATE",
            (job['request_key'],)).fetchone()
        if prior:
            if prior[0].get('request_hash') != job['request_hash']: raise ValueError('Idempotency-Key 冲突')
            return copy.deepcopy(prior[0])
        session = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
            (job['workbench_session_id'],)).fetchone()
        if (not session or session[0] != job['workbench_target_version']
                or (session[1].get('task') or {}).get('id') != parent['job_id']):
            raise ValueError('当前会话任务或版本已变化')
        row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
            (parent['job_id'],)).fetchone()
        if not row or row[0] != parent or not repair_eligibility(row[0])['eligible']:
            raise ValueError('原任务已变化或不允许修复')
        previous = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'template_id'=%s FOR UPDATE",
            (job['template_id'],)).fetchall()
        if any(item[0].get('status') in {'QUEUED', 'RUNNING', 'RECONCILING'} for item in previous):
            raise ValueError('该原件已有活动或结果未知的任务')
        used = max((item[0].get('repair_attempt', 0) for item in previous), default=0)
        from .structure_repair_policy import next_attempt
        if used != parent.get('repair_attempt', 0) or job['repair_attempt'] != next_attempt(parent):
            raise ValueError('修复次数已变化或超出已确认授权')
        source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
            'WHERE template_id=%s FOR UPDATE', (job['template_id'],)).fetchone()
        if (not source or source[0] != job['source_revision'] or not source[1]
                or hashlib.sha256(native_source(source[1])).hexdigest() != job['repair_plan']['source_sha256']):
            raise ValueError('原件版本或哈希已变化')
        from .workflow_policy import workflow_busy
        if workflow_busy(session[1]): raise ValueError('整卷流程执行中，不可修复')
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)',
            (job['exam_id'], json.dumps(job)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING",
            (job['job_id'],))
        state = dict(session[1])
        state['task'] = {'id': job['job_id'], 'status': 'QUEUED', 'stage': 'queued', 'progress': 0}
        message = {'id': job['workbench_message_id'], 'role': 'user', 'text': '修复结构绑定（会调用模型）',
            'created_at': job['created_at'], 'execution': {'status': 'PENDING',
                'summary': '原结构已冻结，正在进行一次受限绑定修复。', 'version': job['workbench_target_version']}}
        conn.execute('INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) '
            'VALUES (%s,%s,%s,%s,%s::jsonb)', (job['workbench_message_id'], job['workbench_session_id'],
                job['workbench_target_version'], job['request_hash'], json.dumps(message, ensure_ascii=False)))
        conn.execute('UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() '
            'WHERE session_id=%s', (json.dumps(state), job['workbench_session_id']))
    return job
