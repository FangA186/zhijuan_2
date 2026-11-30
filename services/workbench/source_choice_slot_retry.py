"""Regenerate only the failed slots of a source-choice revision; keep good results.

The 27 accepted drafts are copied to the new job id so the authoring worker only
runs the rejected slot. Old usage and the rejected candidate run stay archived in
`generation_job_history`; no rejected output is replayed.
"""
from copy import deepcopy
from datetime import datetime, timezone
import json
from uuid import uuid4

from services.api.repositories import PostgresJobRepository
from .repository import WorkbenchConflict, WorkbenchRepository
from .plan_resume_guard import digest


def _confirmed_plan(job, now):
    plan = deepcopy(job['plan_snapshot'])
    plan.update(confirmed=True, confirmed_at=now, confirmed_by='teacher:source-choice-revision')
    return plan


def request_source_choice_slot_retry(session_id, version, key, job_id, authorize, *, repository=None):
    if authorize is not True:
        raise ValueError('必须明确授权新的学生卷生成')
    if not isinstance(key, str) or not key.strip() or len(key) > 200:
        raise ValueError('Idempotency-Key 必填且最多200字符')
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    if not job or job.get('workbench_session_id') != session_id:
        raise ValueError('生成任务不存在或不属于当前会话')
    session = WorkbenchRepository(repo).get(session_id)
    if not session or session['version'] != version:
        raise ValueError('会话版本已变化，请重新读取')
    state = session['state']
    workflow = state.get('workflow') or {}
    if (job.get('status') != 'PARTIAL_FAILED' or workflow.get('generation_job_id') != job_id
            or (state.get('task') or {}).get('id') != job_id):
        raise ValueError('仅当前部分失败的生成任务可只重试失败题')
    failed = [slot['slot_id'] for slot in job['slots'] if slot.get('status') == 'FAIL']
    if not failed or len(failed) > 5:
        raise ValueError('没有可安全重试的失败题')
    frozen = job.get('reference_layout_snapshot') or {}
    if (frozen.get('mode') != 'pdf_components'
            or (state.get('structure') or {}).get('version') != frozen.get('structure_version')):
        raise ValueError('会话结构或版式与冻结任务不一致')
    prior = workflow.get('source_choice_slot_retry') or {}
    if prior.get('request_key') == key:
        return job
    results = {row['slot_id'] for row in repo.results(job_id)}
    if set(failed) & results:
        raise ValueError('失败题已有结果，请核对后再操作')
    if len(results) != len(job['slots']) - len(failed):
        raise ValueError('已完成结果与任务槽位不一致')
    now = datetime.now(timezone.utc).isoformat()
    plan = _confirmed_plan(job, now)
    new = {k: deepcopy(v) for k, v in job.items() if k not in {
        'activity', 'activity_seq', 'run_refs', 'logs', 'failed_generation_retries',
        'plan_resume_authorization', 'preflight_recoveries'}}
    new.update(job_id=str(uuid4()), version=1, status='QUEUED', started_at=None, updated_at=now,
               error=None, error_code=None, tokens_used=None, tokens_used_known=False,
               estimated_cost_cny=None, usage_status='UNKNOWN', activity=[], activity_seq=0,
               run_refs={}, logs=[], plan_snapshot=plan,
               slots=[{**deepcopy(slot), 'status': 'PENDING' if slot['slot_id'] in failed else 'REVIEW_REQUIRED',
                       **({'failure': None} if slot['slot_id'] in failed else {})} for slot in job['slots']],
               completed_slots=len(results),
               source_choice_slot_retry={'request_key': key, 'previous_job_id': job_id,
                   'previous_job_version': job['version'], 'failed_slots': failed,
                   'request_hash': digest([session_id, version, job_id, failed, True]), 'created_at': now})
    for slot in new['slots']:
        if slot['slot_id'] in failed:
            for stale in ('failure', 'error', 'error_code', 'diagnostic'):
                slot.pop(stale, None)
            # A retried slot starts a fresh repair budget; the archived attempt keeps
            # its own repair_attempt/run refs in generation_job_history.
            slot['repair_attempt'] = 0
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for lock in (session['exam_id'], 'workbench:' + session_id):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                           (session_id,)).fetchone()
        draft = conn.execute('SELECT version,state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE',
                             (session['exam_id'],)).fetchone()
        current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                               (session['exam_id'],)).fetchone()
        if (not row or row[0] != version or row[1] != session['state'] or not draft
                or not current or current[0] != job):
            raise WorkbenchConflict('会话、任务或规格已变化')
        conn.execute('INSERT INTO generation_job_history(job_id,exam_id,snapshot) '
                     'VALUES (%s,%s,%s::jsonb) ON CONFLICT DO NOTHING',
                     (job_id, session['exam_id'], json.dumps(job)))
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb) '
                     'ON CONFLICT (exam_id) DO UPDATE SET snapshot=EXCLUDED.snapshot',
                     (session['exam_id'], json.dumps(new)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') "
                     'ON CONFLICT DO NOTHING', (new['job_id'],))
        conn.execute('INSERT INTO generation_job_results(job_id,slot_id,candidate,validation,revision) '
                     'SELECT %s,slot_id,candidate,validation,revision FROM generation_job_results '
                     'WHERE job_id=%s AND NOT (slot_id=ANY(%s))',
                     (new['job_id'], job_id, failed))
        draft_state = deepcopy(draft[1])
        draft_state['blueprint'] = deepcopy(plan)
        conn.execute('UPDATE generation_exam_state SET version=version+1,state=%s::jsonb WHERE exam_id=%s',
                     (json.dumps(draft_state), session['exam_id']))
        state2 = deepcopy(session['state'])
        state2['workflow'] = {**deepcopy(workflow), 'stage': 'generating',
            'generation_job_id': new['job_id'], 'summary': '只重新生成未通过检查的题；已通过草稿保留。',
            'source_choice_slot_retry': {'request_key': key, 'previous_job_id': job_id,
                                         'new_job_id': new['job_id']}}
        state2['task'] = {'id': new['job_id'], 'status': 'QUEUED', 'stage': 'generation', 'progress': None}
        cursor = conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,'
                              'updated_at=now() WHERE session_id=%s AND version=%s',
                              (json.dumps(state2), session_id, version))
        if cursor.rowcount != 1:
            raise WorkbenchConflict('会话版本已变化')
    return new
