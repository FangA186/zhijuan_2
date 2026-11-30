"""Explicit durable semantic rebind admission, with frozen source and session."""
import copy
import hashlib
import json
from datetime import datetime, timedelta
from .repository import WorkbenchRepository
from .native_template_workflow import freeze_native
from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import TemplateDocumentRepository


SEMANTIC_REBIND_TIMEOUT_SECONDS = 1800


def semantic_deadline(created_at):
    return (datetime.fromisoformat(created_at) + timedelta(seconds=SEMANTIC_REBIND_TIMEOUT_SECONDS)).isoformat()


def request_semantic_rebind(session_id, version, key, *, repository=None, runtime=None):
    from .semantic_rebind_runtime import TemplateSemanticRebindRuntime
    jobs = ParseJobRepository(repository)
    request_hash = hashlib.sha256(json.dumps([session_id, version, 'semantic-rebind']).encode()).hexdigest()
    prior = jobs.find_request_key(key)
    if prior:
        if prior.get('request_hash') != request_hash: raise ValueError('Idempotency-Key 冲突')
        return prior
    session = WorkbenchRepository(jobs.jobs).get(session_id)
    if not session or session['version'] != version: raise ValueError('会话版本已变化')
    state = session['state']; structure = state.get('structure'); native = state.get('native_template')
    if not structure or not native: raise ValueError('当前会话没有可校正的原生模板')
    templates = TemplateDocumentRepository(jobs.jobs)
    bundle = templates.get_source_bundle(structure['template_id'])
    if not bundle or not bundle.get('complete') or bundle.get('errors'): raise ValueError('原件不完整')
    frozen = freeze_native(native, structure, bundle)
    agent = runtime or TemplateSemanticRebindRuntime()
    agent.require_isolated_profile()
    job = jobs.new_job(structure['template_id'], key, request_hash, 1,
        source_revision=templates.get_source_revision(structure['template_id']), output_mode='structure_only',
        workbench_session_id=session_id, workbench_target_version=version)
    job.update(semantic_rebind=True, semantic_original_structure=copy.deepcopy(structure),
        semantic_original_native=copy.deepcopy(native), semantic_frozen=frozen, max_calls=1, planned_calls=1,
        deadline_utc=semantic_deadline(job['created_at']), workbench_message_id='semantic-rebind:' + key)
    return _admit(jobs, job, state, runtime=agent)


def _admit(jobs, job, original_state, runtime=None):
    with jobs.psycopg.connect(jobs.dsn) as conn, conn.transaction():
        for lock in ('parse-template:' + job['template_id'], 'parse:' + job['request_key']):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        prior = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'request_key'=%s FOR UPDATE",
            (job['request_key'],)).fetchone()
        if prior:
            if prior[0].get('request_hash') != job['request_hash']: raise ValueError('Idempotency-Key 冲突')
            return prior[0]
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE',
            (job['workbench_session_id'],)).fetchone()
        if not row or row[0] != job['workbench_target_version'] or row[1] != original_state:
            raise ValueError('当前会话已变化')
        from .workflow_policy import workflow_busy
        if workflow_busy(row[1]): raise ValueError('整卷流程执行中，不可校正')
        previous = conn.execute("SELECT snapshot FROM generation_jobs WHERE snapshot->>'template_id'=%s FOR UPDATE",
            (job['template_id'],)).fetchall()
        from .semantic_retry_evidence import blocking_semantic_jobs
        if blocking_semantic_jobs([r[0] for r in previous]):
            raise ValueError('该原件已有活动或结果未知的任务')
        source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
            'WHERE template_id=%s FOR UPDATE', (job['template_id'],)).fetchone()
        if not source or source[0] != job['source_revision'] or freeze_native(
                job['semantic_original_native'], job['semantic_original_structure'], source[1]) != job['semantic_frozen']:
            raise ValueError('原件或原生绑定已变化')
        from .semantic_rebind_feedback import freeze_rejected_feedback
        parent_id = (original_state.get('task') or {}).get('id')
        parent = next((item[0] for item in previous if item[0].get('job_id') == parent_id), None)
        feedback = freeze_rejected_feedback(parent, job, source[1], runtime)
        from .semantic_rebind_feedback_candidate import rejected_feedback_candidate
        if feedback is None and rejected_feedback_candidate(parent, job, source[1]):
            raise ValueError('旧拒绝提案暂不能核验为受限修复输入，未新增模型调用')
        if feedback is not None: job['semantic_repair_feedback'] = feedback
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)', (job['exam_id'], json.dumps(job)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') ON CONFLICT DO NOTHING", (job['job_id'],))
        state = dict(row[1]); state['task'] = {'id': job['job_id'], 'status': 'QUEUED', 'stage': 'queued', 'progress': 0}
        message = {'id': job['workbench_message_id'], 'role': 'user', 'text': '校正材料与表格绑定（会调用模型）',
            'created_at': job['created_at'], 'execution': {'status': 'PENDING', 'summary': '原件和结构已冻结，正在校正材料语义绑定。', 'version': row[0]}}
        conn.execute('INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) '
            'VALUES (%s,%s,%s,%s,%s::jsonb)', (job['workbench_message_id'], job['workbench_session_id'], row[0], job['request_hash'], json.dumps(message, ensure_ascii=False)))
        conn.execute('UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s',
            (json.dumps(state), job['workbench_session_id']))
    return job


def save_semantic_result(job, jobs, bundle, payload):
    from .native_semantic_compiler import compile_semantic_rebind
    from .structure_worker import _update
    _update(jobs, job['job_id'], semantic_proposal=copy.deepcopy(payload))
    validate_semantic_job(job, jobs, bundle)
    if (jobs.get(job['job_id']) or {}).get('stop_requested'):
        raise ValueError('语义校正已取消，候选保留但未采用')
    templates = TemplateDocumentRepository(jobs.jobs)
    session = WorkbenchRepository(jobs.jobs).get(job['workbench_session_id'])
    if (templates.get_source_revision(job['template_id']) != job['source_revision'] or not session
            or session['version'] != job['workbench_session_version']
            or (session['state'].get('task') or {}).get('id') != job['job_id']
            or freeze_native(session['state']['native_template'], session['state']['structure'], bundle) != job['semantic_frozen']):
        raise ValueError('语义校正期间原件、会话或绑定已变化，候选未采用')
    structure = copy.deepcopy(job['semantic_original_structure'])
    structure['version'] += 1
    from .semantic_rebind_feedback import validate_bounded_repair, validate_feedback
    from services.api.settings import settings
    validate_feedback(job.get('semantic_repair_feedback'), job, settings.deepseek_model_id)
    validate_bounded_repair(payload, job.get('semantic_repair_feedback'))
    native = compile_semantic_rebind(bundle, structure, payload, previous_record=job['semantic_original_native'])
    from .template_binding import save_structure_version
    save_structure_version(job['template_id'], structure, bundle)
    WorkbenchRepository(jobs.jobs).save_structure(job['workbench_session_id'], job['workbench_session_version'],
        structure, [], native_template=native, message_id=job['workbench_message_id'])
    from .structure_worker import _update
    return _update(jobs, job['job_id'], status='COMPLETED', stage='done', output_structure=structure,
        semantic_proposal=payload, output_draft_version=structure['version'], error=None, error_code=None)


def validate_semantic_job(job, jobs, bundle):
    latest = jobs.get(job['job_id']) or job
    if latest.get('stop_requested') or latest.get('superseded_by'):
        raise ValueError('旧语义校正已放弃，结果不得采用')
    templates = TemplateDocumentRepository(jobs.jobs)
    session = WorkbenchRepository(jobs.jobs).get(job['workbench_session_id'])
    if (job.get('max_calls') != 1 or templates.get_source_revision(job['template_id']) != job['source_revision']
            or not session or session['version'] != job['workbench_session_version']
            or (session['state'].get('task') or {}).get('id') != job['job_id']
            or freeze_native(session['state']['native_template'], session['state']['structure'], bundle) != job['semantic_frozen']):
        raise ValueError('语义校正冻结上下文已变化，未调用或采用模型')
