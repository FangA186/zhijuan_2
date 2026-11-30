"""Freeze the reviewed proposal; reject stale identities before any business mutation."""
import copy
import json
from services.workbench.repository import WorkbenchConflict
from .repository import RequirementsRepository
from .catalogue import digest
from .input import prepare_input, session_epoch
from .validation import validate_proposal


def confirmed_scope(session, values, interpretation_id):
    confirmation = session['state'].get('requirements_confirmation') or {}
    if not interpretation_id or confirmation.get('job_id') != interpretation_id:
        raise ValueError('请先由AI理解要求并确认结果，不能直接冻结自然语言范围')
    if confirmation['values'] != {k: v for k, v in values.items() if k in confirmation['values']}:
        raise ValueError('填写内容已变化，请重新理解并确认')
    from .input import confirmed_epoch
    if confirmation.get('epoch') != confirmed_epoch(session, confirmation):
        raise ValueError('材料或结构已变化，请重新理解并确认')
    from .source_state import source_state
    if confirmation.get('source_state', {}) != source_state(session):
        raise ValueError('补充材料来源已变化，请重新理解并确认')
    return copy.deepcopy(confirmation)


def confirm(sid, version, job_id, proposal_hash, values, key, *, repository=None):
    repo = repository or RequirementsRepository()
    session = repo.session(sid)
    job = repo.jobs.get_by_job_id(job_id)
    if not session or not job or job.get('session_id') != sid:
        raise ValueError('需求理解结果不属于当前会话')
    existing = session['state'].get('requirements_confirmation') or {}
    if existing.get('job_id') == job_id and existing.get('proposal_hash') == proposal_hash and existing.get('values') == values:
        confirmed_scope(session, values, job_id)
        return session
    result = job.get('result') or {}
    if job['status'] != 'COMPLETED' or result.get('questions') or not result.get('proposal'):
        raise ValueError('需求理解尚未就绪或存在待确认问题，请补充要求后重新理解')
    if digest(result['proposal']) != proposal_hash or values != job['input']['values']:
        raise ValueError('需求候选或表单已变化，请重新理解')
    from .semantic_review import assert_reviewed
    assert_reviewed(job)
    command = 'requirements-confirm:' + sid + ':' + key
    request_hash = digest([sid, version, job_id, proposal_hash, values])
    with repo.jobs.psycopg.connect(repo.jobs.dsn) as conn:
        prior = conn.execute('SELECT result FROM workbench_commands WHERE command_id=%s', (command,)).fetchone()
    if prior:
        if prior[0].get('request_hash') != request_hash: raise WorkbenchConflict('幂等键已用于不同确认')
        return repo.session(sid)
    fresh = prepare_input(session, values)
    if fresh['input_hash'] != job['input']['input_hash']:
        raise WorkbenchConflict('材料、教材目录或要求已变化，不能确认旧理解结果')
    checked = validate_proposal(result['proposal'], fresh['sources'], fresh['catalogue'], fresh['structure'], values['total_score_x100'])
    if checked['questions']: raise ValueError('仍有未解决问题，不能确认')
    structure = checked['structure']
    changed = structure != fresh['structure']
    if changed: structure['version'] = fresh['structure']['version'] + 1
    native = session['state'].get('native_template')
    if changed and native:
        from services.workbench.native_template_workflow import recompile_structure
        from services.template_documents.repository import TemplateDocumentRepository
        native = recompile_structure(native, fresh['structure'], structure,
            TemplateDocumentRepository(repo.jobs).get_source_bundle(structure['template_id']) or {})
    with repo.jobs.psycopg.connect(repo.jobs.dsn) as conn, conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:' + sid,))
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE', (sid,)).fetchone()
        if not row or row[0] != version: raise WorkbenchConflict('会话已变化，不能确认旧结果')
        from .source_state import assert_source_state
        assert_source_state(conn, fresh)
        state = row[1]
        if (state.get('requirements_interpretation') or {}).get('job_id') != job_id:
            raise WorkbenchConflict('已有新的需求理解结果')
        state['structure'] = structure
        if changed:
            state.pop('native_template', None)
            if native: state['native_template'] = native
            if state.get('reference_layout'):
                state['reference_layout'] = {**state['reference_layout'], 'status': 'STALE', 'invalidated_reason': '教师确认了新的题型或分值'}
            state['structure_binding_stage'] = {'status': 'PENDING', 'structure_version': structure['version']}
        from services.workbench.structure_evidence import invalidate_structure_evidence
        workflow = invalidate_structure_evidence(state.get('workflow'))
        for name in ('confirmed_template', 'authorization', 'plan_id', 'generation_job_id'): workflow.pop(name, None)
        workflow.update(stage='specification', summary='AI理解结果已确认，准备按新要求规划。')
        state['workflow'] = workflow
        confirmation = {'job_id': job_id, 'proposal_hash': proposal_hash, 'values': values,
                        'scope': checked['scope'], 'requirements': result['proposal']['requirements'],
                        'sources': fresh['sources'], 'source_state': fresh.get('source_state', {}), 'catalogue_hash': fresh['catalogue_hash'],
                        'catalogue': fresh['catalogue'], 'status': 'CONFIRMED', 'budget_enabled': job.get('budget_enabled', False)}
        if fresh.get('curriculum_selection'): confirmation['curriculum_selection'] = fresh['curriculum_selection']
        projected = {**session, 'state': state}
        confirmation['epoch'] = session_epoch(projected)
        state['requirements_confirmation'] = confirmation
        state['requirements_interpretation']['status'] = 'CONFIRMED'
        state['task'] = None
        old_plan = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE', ('planning:' + session['exam_id'],)).fetchone()
        if old_plan and old_plan[0].get('status') == 'PAUSED':
            old = old_plan[0]
            old.update(status='CANCELLED', version=old['version'] + 1, error='教师确认新需求，旧规划修复已停止')
            conn.execute('UPDATE generation_jobs SET snapshot=%s::jsonb WHERE exam_id=%s', (json.dumps(old), 'planning:' + session['exam_id']))
        draft = conn.execute('SELECT version,state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE', (session['exam_id'],)).fetchone()
        if draft:
            exam = draft[1]
            exam.update(validation={}, adjudications={}, template_selection=None)
            if exam.get('blueprint'): exam['blueprint']['confirmed'] = False
            conn.execute('UPDATE generation_exam_state SET version=version+1,state=%s::jsonb WHERE exam_id=%s', (json.dumps(exam), session['exam_id']))
        conn.execute("UPDATE workbench_files SET file=jsonb_set(file,'{status}','\"STALE\"'::jsonb) WHERE session_id=%s AND kind='generated'", (sid,))
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s', (json.dumps(state), sid))
        conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES (%s,%s,%s,'APPLIED',%s::jsonb)",
                     (command, sid, version, json.dumps({'request_hash': request_hash, 'job_id': job_id})))
    return repo.session(sid)
