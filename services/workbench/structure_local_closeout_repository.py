"""Transactional repository operation for the single reviewed local-expiry incident."""
import copy
import json
from .structure_local_closeout import (JOB, SESSION, TEMPLATE, SOURCE_REVISION,
    CODE, MESSAGE, closeout_snapshot, digest)


def apply_local_closeout(repo, expected_job, expected_session, expected_bundle, audit):
    """No outbox insertion, deadline extension, model request or external state mutation."""
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for key in (expected_job['exam_id'], 'workbench:' + SESSION):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (key,))
        row = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'job_id'=%s FOR UPDATE",
                           (JOB,)).fetchone()
        session = conn.execute('SELECT version,snapshot,exam_id FROM workbench_sessions '
                               'WHERE session_id=%s FOR UPDATE', (SESSION,)).fetchone()
        source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
                              'WHERE template_id=%s FOR SHARE', (TEMPLATE,)).fetchone()
        if (not row or row[0] != expected_job or not session
                or session[0] != expected_session['version'] or session[1] != expected_session['state']
                or session[2] != expected_session['exam_id'] or not source
                or source[0] != SOURCE_REVISION or digest(source[1]) != digest(expected_bundle)):
            raise ValueError('LOCAL_CLOSEOUT_CAS_CHANGED')
        outbox = conn.execute('SELECT id,event_type,dispatched_at FROM generation_job_outbox '
                              'WHERE job_id=%s FOR UPDATE', (JOB,)).fetchall()
        if (len(outbox) != 1 or outbox[0][0] != 107 or outbox[0][1] != 'dispatch:1'
                or outbox[0][2] is None):
            raise ValueError('LOCAL_CLOSEOUT_OUTBOX_CHANGED')
        if conn.execute('SELECT 1 FROM generation_job_results WHERE job_id=%s LIMIT 1', (JOB,)).fetchone():
            raise ValueError('LOCAL_CLOSEOUT_RESULT_EXISTS')
        updated = closeout_snapshot(row[0], expected_session, source[1], audit)
        cursor = conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s '
            "AND snapshot->>'job_id'=%s AND (snapshot->>'version')::int=%s",
            (json.dumps(updated), expected_job['exam_id'], JOB, expected_job['version']))
        if cursor.rowcount != 1:
            raise ValueError('LOCAL_CLOSEOUT_JOB_CAS')
        state = copy.deepcopy(session[1])
        state['task'] = {**state['task'], 'status': 'FAILED', 'stage': 'failed',
                         'progress': None, 'error_code': CODE, 'error': MESSAGE}
        cursor = conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,'
            'updated_at=now() WHERE session_id=%s AND version=%s',
            (json.dumps(state), SESSION, expected_session['version']))
        if cursor.rowcount != 1:
            raise ValueError('LOCAL_CLOSEOUT_SESSION_CAS')
    return updated
