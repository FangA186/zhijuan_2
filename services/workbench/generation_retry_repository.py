"""Atomic failed-slot requeue under session/spec/plan/native and full-job CAS."""
import copy
import json
from datetime import datetime, timezone
from services.api.job_attempts import prepare_resume
from services.api.job_native_admission import assert_native_job_snapshot
from .generation_retry_evidence import failed_slots, run_audit


def assert_retry_frozen(conn, session, job):
    draft = conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s FOR SHARE',
                         (job['exam_id'],)).fetchone()
    revision = conn.execute('SELECT spec_revision FROM generation_exam_revisions WHERE exam_id=%s FOR SHARE',
                            (job['exam_id'],)).fetchone()
    if (not draft or not revision or revision[0] != job['spec_revision']
            or draft[0].get('spec_revision') != job['spec_revision']
            or draft[0].get('spec') != job['spec_snapshot']
            or draft[0].get('blueprint') != job['plan_snapshot']
            or not job['plan_snapshot'].get('confirmed')):
        raise ValueError('冻结规格或蓝图已变化，未重新调用')
    from services.api.job_repository_revisions import _published
    if _published(draft[0], job):
        raise ValueError('已发布版本不能重试失败题')
    assert_native_job_snapshot(conn, job, session['state'])


def admit_failed_generation_retry(repo, session, job, results, proofs, key, digest):
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for lock in (job['exam_id'], 'workbench:' + session['session_id']):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                               (job['exam_id'],)).fetchone()
        if not current or current[0].get('job_id') != job['job_id']:
            raise ValueError('当前生成任务已变化')
        for prior in current[0].get('failed_generation_retries', []):
            if prior.get('request_key') == key:
                if prior.get('request_hash') != digest:
                    raise ValueError('Idempotency-Key 冲突')
                return current[0]
        row = conn.execute('SELECT version,snapshot,exam_id FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                           (session['session_id'],)).fetchone()
        if (not row or current[0] != job or row[0] != session['version'] or row[1] != session['state']
                or row[2] != session['exam_id']):
            raise ValueError('生成任务或会话版本已变化')
        from .generation_retry import check_retry_session
        check_retry_session(session, job)
        assert_retry_frozen(conn, session, job)
        slots = failed_slots(job)
        ids = [slot['slot_id'] for slot in slots]
        rows = conn.execute('SELECT slot_id,candidate,validation,revision FROM generation_job_results '
                            'WHERE job_id=%s AND slot_id=ANY(%s) FOR UPDATE', (job['job_id'], ids)).fetchall()
        locked_results = {r[0]: {'candidate': r[1], 'validation': r[2], 'revision': r[3]} for r in rows}
        if locked_results != results or {p['slot_id'] for p in proofs} != set(ids):
            raise ValueError('失败题候选或原生核对证据已变化')
        if results:
            raise ValueError('本入口不覆盖既有失败候选，请使用版本化修订流程')
        updated = copy.deepcopy(job)
        now = datetime.now(timezone.utc).isoformat()
        updated.setdefault('failed_generation_retries', []).append({'request_key': key, 'request_hash': digest,
            'authorize_new_call': True, 'session_version': session['version'], 'job_version': job['version'],
            'created_at': now, 'native_evidence': proofs, 'prior_runs': run_audit(job, slots),
            'failed_slot_ids': ids, 'cost_known': False})
        prepare_resume(updated)
        updated.update(status='QUEUED', version=job['version'] + 1, updated_at=now,
                       completed_slots=sum(s['status'] in {'READY', 'REVIEW_REQUIRED'} for s in updated['slots']))
        cursor = conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s '
            "AND (snapshot->>'version')::int=%s AND snapshot->>'status'='PARTIAL_FAILED'",
            (json.dumps(updated), job['exam_id'], job['version']))
        if cursor.rowcount != 1:
            raise ValueError('生成任务版本已变化，未重新调用')
        conn.execute('INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,%s) ON CONFLICT DO NOTHING',
                     (job['job_id'], f"dispatch:{updated['version']}"))
        state = copy.deepcopy(session['state'])
        workflow = state['workflow']
        for field in ('failure_reason', 'failed_stage', 'render_fit_report', 'requires_teacher_review', 'review_item_count'):
            workflow.pop(field, None)
        workflow.update(stage='generating', summary='正在单独重试失败题；已保存好题保留，旧费用仍按原记录核对。')
        state['task'] = {'id': job['job_id'], 'status': 'QUEUED', 'stage': 'generation', 'progress': None}
        cursor = conn.execute('UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() '
            'WHERE session_id=%s AND version=%s', (json.dumps(state), session['session_id'], session['version']))
        if cursor.rowcount != 1:
            raise ValueError('会话版本已变化，未重新调用')
    return updated
