"""Explicitly abandon an unresolved student attempt without settling or replaying it."""
import copy
import json
from datetime import datetime, timezone
from services.api.repositories import PostgresJobRepository
from services.api.job_attempts import prepare_resume, generation_ref, run_record_key
from services.hermes_adapter.http_adapter import HermesHttpAdapter
from .repository import WorkbenchRepository
from .plan_resume_guard import digest
from .generation_retry_repository import assert_retry_frozen
from .generation_retry_evidence import run_audit


def current_author_records(job, slot):
    base = run_record_key(slot, 'author')
    return {k:v for k,v in job.get('run_refs', {}).get(slot['slot_id'], {}).items()
            if k == base or k.startswith(base + ':repair:')}


def replacement_slots(job):
    if (job.get('status') not in {'RECONCILING', 'PAUSED', 'PARTIAL_FAILED'} or job.get('generation_mode') != 'student_only'
            or (job.get('reference_layout_snapshot') or {}).get('mode') != 'native'):
        raise ValueError('仅原版式学生卷待核对任务可授权放弃旧结果')
    pending = [s for s in job['slots'] if s['status'] not in {'READY', 'REVIEW_REQUIRED'}]
    if not pending or (job['status'] == 'RECONCILING' and not any(
            (s.get('failure') or {}).get('code') in {'HERMES_PROVIDER_RECONCILE', 'HERMES_DEADLINE_RECONCILE'} for s in pending)):
        raise ValueError('没有可明确放弃的作者未知调用')
    for slot in pending:
        if slot['status'] not in {'PENDING', 'FAIL', 'AUTHORING'}:
            raise ValueError('存在不支持的题目状态')
        unstarted = (job['status'] == 'PAUSED' and slot['status'] == 'AUTHORING'
            and not slot.get('failure') and not current_author_records(job, slot))
        paused_author = job['status'] == 'PAUSED' and slot['status'] == 'AUTHORING' and bool(current_author_records(job, slot))
        if slot['status'] != 'PENDING' and not unstarted and not paused_author and (slot.get('failure') or {}).get('phase') != 'author':
            raise ValueError('只能替代作者调用，不能覆盖其他阶段')
    return pending


def terminal_proofs(job, slots, transport, repository=None):
    proofs = []
    for slot in slots:
        unstarted = (job['status'] == 'PAUSED' and slot['status'] == 'AUTHORING'
            and not slot.get('failure') and not current_author_records(job, slot))
        if slot['status'] == 'PENDING' or unstarted:
            if current_author_records(job, slot):
                raise ValueError('待执行题已存在运行，不能推定未执行')
            continue
        record = job.get('run_refs', {}).get(slot['slot_id'], {}).get(
            run_record_key(slot, 'author', slot.get('repair_attempt', 0)), {})
        ref = generation_ref(job['job_id'], slot) + ':author'
        if slot.get('repair_attempt'): ref += ':repair:' + str(slot['repair_attempt'])
        rid = record.get('run_id')
        if record.get('task_ref') != ref or not isinstance(rid, str) or not (rid.startswith('run_') or rid == ref):
            raise ValueError('原调用身份不完整')
        if callable(getattr(type(transport),'get_terminal',None)):
            value = transport.get_terminal(rid)
            if not isinstance(value,dict):raise ValueError('原运行尚无可核对终态')
        else:
            response = transport._request('GET', '/v1/runs/' + rid, timeout=5)
            if response.status_code != 200: raise ValueError('无法读取原运行')
            value = response.json()
        from services.api.settings import settings
        if (value.get('run_id') != rid or value.get('model') != settings.deepseek_model_id
                or value.get('partial') is not False
                or (value.get('interrupted') is not False and value.get('status') != 'cancelled')):
            raise ValueError('原Hermes任务身份或完整性不匹配，不能替代')
        if value.get('status') == 'completed' and value.get('completed') is True:
            if repository is None: raise ValueError('完整结果必须重新核对业务检查')
            from .generation_rejected_output import rejected_output_proof
            extra = rejected_output_proof(job, slot, value, repository)
        elif value.get('status') in {'failed', 'cancelled'} and value.get('completed') is False:
            extra = {'provider_result': 'UNKNOWN',
                'discarded_output_sha256': digest(value.get('output')) if value.get('output') else None}
        else: raise ValueError('原Hermes任务尚未停止，不能替代')
        proofs.append({'slot_id': slot['slot_id'], 'run_id': rid, 'task_ref': ref,
            'hermes_status': value['status'], 'cost_known': False, **extra})
    return proofs


def replacement_snapshot(job, proofs, key, request_hash, session_version):
    updated = copy.deepcopy(job)
    slots = replacement_slots(job)
    now = datetime.now(timezone.utc).isoformat()
    updated.setdefault('abandoned_generation_attempts', []).append({
        'replacement_reason': ('completed_output_rejected' if proofs and all(p.get('provider_result')=='COMPLETED_OUTPUT_REJECTED' for p in proofs)
                               else 'unresolved_or_failed_attempt'),
        'request_key': key, 'request_hash': request_hash, 'session_version': session_version,
        'job_version': job['version'], 'created_at': now, 'authorize_new_call': True,
        'abandon_unknown_result': True, 'duplicate_cost_accepted': True, 'cost_known': False,
        'native_evidence': proofs, 'prior_runs': run_audit(job, slots),
        'prior_slot_states': [{k: copy.deepcopy(s.get(k)) for k in
            ('slot_id', 'status', 'failure', 'resume_attempt', 'repair_attempt')} for s in slots]})
    prepare_resume(updated)
    updated.update(status='QUEUED', version=job['version'] + 1, updated_at=now,
        completed_slots=sum(s['status'] in {'READY', 'REVIEW_REQUIRED'} for s in updated['slots']))
    return updated


def request_replacement(session_id, version, key, job_id, authorize, abandon, *, repository=None, transport=None):
    if authorize is not True or abandon is not True:
        raise ValueError('必须明确接受旧结果未知及可能重复计费，再授权替代调用')
    repo = repository or PostgresJobRepository()
    job = repo.get_by_job_id(job_id)
    h = digest([session_id, version, job_id, 'abandon-unknown-result', True])
    if not job or job.get('workbench_session_id') != session_id: raise ValueError('当前任务不存在')
    for old in job.get('abandoned_generation_attempts', []):
        if old['request_key'] == key:
            if old['request_hash'] != h: raise ValueError('Idempotency-Key冲突')
            return job
    session = WorkbenchRepository(repo).get(session_id)
    if (not session or session['version'] != version or session['exam_id'] != job['exam_id']
            or session['state'].get('task', {}).get('id') != job_id
            or session['state'].get('workflow', {}).get('generation_job_id') != job_id):
        raise ValueError('会话版本或当前任务已变化')
    slots = replacement_slots(job)
    from services.exam.question_service import QuestionService
    proofs = terminal_proofs(job, slots, transport or QuestionService.get_adapter(), repo)
    updated = replacement_snapshot(job, proofs, key, h, version)
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for lock in (job['exam_id'], 'workbench:' + session_id):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                               (job['exam_id'],)).fetchone()
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
                           (session_id,)).fetchone()
        if not current or current[0] != job or not row or row[0] != version or row[1] != session['state']:
            raise ValueError('会话或任务已变化，未调用')
        assert_retry_frozen(conn, session, job)
        results = conn.execute('SELECT slot_id,candidate,validation,revision FROM generation_job_results '
            'WHERE job_id=%s AND slot_id=ANY(%s) FOR UPDATE', (job_id,[s['slot_id'] for s in slots])).fetchall()
        from services.exam.question_revisions import content_hash
        for slot_id,candidate,validation,revision in results:
            slot = next(s for s in slots if s['slot_id'] == slot_id)
            archive = conn.execute('SELECT content_hash FROM generation_job_result_revisions '
                'WHERE job_id=%s AND slot_id=%s AND revision=%s',(job_id,slot_id,revision)).fetchone()
            authorized = any(p.get('slot_id') == slot_id and p.get('prior_revision') == revision
                and p.get('prior_result_hash') == slot.get('prior_result_hash')
                for audit in job.get('native_shape_repairs', []) for p in audit.get('prior_results', []))
            if (not authorized or slot.get('replacement_result_revision') != revision+1 or validation.get('overall_status') != 'FAIL'
                    or not archive or archive[0] != slot.get('prior_result_hash')
                    or content_hash(candidate) != slot.get('prior_result_hash')):
                raise ValueError('已有候选只能在已归档且检查失败的版本化修复中继续')
        conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s',
                     (json.dumps(updated), job['exam_id']))
        conn.execute('INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,%s) ON CONFLICT DO NOTHING',
                     (job_id, 'dispatch:' + str(updated['version'])))
        state = copy.deepcopy(session['state'])
        rejected = proofs and all(p.get('provider_result')=='COMPLETED_OUTPUT_REJECTED' for p in proofs)
        summary = ('只修复未通过校验的旧候选，保留旧运行与已完成题。' if rejected else
                   '已明确放弃旧未知结果，保留记录与已完成题，正在进行新替代尝试。')
        state['workflow'].update(stage='generating', summary=summary)
        state['task'] = {'id': job_id, 'status': 'QUEUED', 'stage': 'generation', 'progress': None}
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() '
                     'WHERE session_id=%s AND version=%s', (json.dumps(state), session_id, version))
    return updated
