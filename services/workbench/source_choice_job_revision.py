"""Archive a completed PDF-component job and admit a source-proven choice revision."""
from copy import deepcopy
from datetime import datetime, timezone
import json

from services.api.repositories import PostgresJobRepository
from .repository import WorkbenchConflict, WorkbenchRepository
from .pdf_component_rebase import rebase_structure
from .pdf_component_workflow import freeze_pdf_components
from .plan_resume_guard import digest
from .source_choice_job import build_revision_job, revision_plan, validate_preconditions
from .source_choice_revision import corrected_structure


def _request_hash(session_id, version, job_id, brief):
    return digest([session_id, version, job_id, brief, True])


def request_source_choice_revision(session_id, version, key, job_id, authorize,
                                   slot_brief=None, *, repository=None):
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
    validate_preconditions(session, job)
    prior = (session['state'].get('workflow') or {}).get('source_choice_revision') or {}
    request_hash = _request_hash(session_id, version, job_id, slot_brief)
    if prior.get('request_key') == key:
        if prior.get('previous_job_id') != job_id or prior.get('request_hash') != request_hash:
            raise ValueError('Idempotency-Key 已用于其他请求')
        return job
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        for lock in (session['exam_id'], 'workbench:' + session_id):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', (lock,))
        row = conn.execute('SELECT version,snapshot,exam_id FROM workbench_sessions '
                           'WHERE session_id=%s FOR UPDATE', (session_id,)).fetchone()
        draft = conn.execute('SELECT version,state FROM generation_exam_state '
                             'WHERE exam_id=%s FOR UPDATE', (session['exam_id'],)).fetchone()
        current = conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',
                               (session['exam_id'],)).fetchone()
        revision = conn.execute('SELECT spec_revision FROM generation_exam_revisions '
                                'WHERE exam_id=%s FOR SHARE', (session['exam_id'],)).fetchone()
        if (not row or row[0] != version or row[1] != session['state'] or row[2] != session['exam_id']
                or not draft or not current or current[0] != job
                or not revision or revision[0] != job['spec_revision']):
            raise WorkbenchConflict('会话、任务或规格已变化')
        state = row[1]
        structure, proof = corrected_structure(state)
        binding = rebase_structure(state['pdf_component_template']['binding'],
                                   state['structure'], structure, proof)
        plan = revision_plan(job, structure, proof, slot_brief)
        state2 = deepcopy(state)
        state2['structure'] = structure
        state2['pdf_component_template'] = {**deepcopy(state['pdf_component_template']), 'binding': binding}
        if isinstance(state2.get('structure_binding_stage'), dict):
            state2['structure_binding_stage'] = {**state2['structure_binding_stage'],
                                                 'structure_version': structure['version']}
        source = conn.execute('SELECT source_bundle FROM exam_template_document_sources '
                              'WHERE template_id=%s FOR SHARE', (structure['template_id'],)).fetchone()
        if not source or not source[0]:
            raise ValueError('受信原件缺失，不能重冻结版式')
        frozen = freeze_pdf_components(state2, source[0])
        new_job = build_revision_job(job, plan, frozen, session_id, proof, key, version, slot_brief)
        from services.exam.template_generation import frozen_template_context
        from services.exam.template_constraints import validate_generation_slot
        context = frozen_template_context(new_job['spec_snapshot'],
                                          new_job['plan_snapshot']['template_snapshot'])
        for slot in new_job['plan_snapshot']['slots']:
            validate_generation_slot(context, slot)
        now = datetime.now(timezone.utc).isoformat()
        conn.execute('INSERT INTO generation_job_history(job_id,exam_id,snapshot) '
                     'VALUES (%s,%s,%s::jsonb) ON CONFLICT DO NOTHING',
                     (job['job_id'], session['exam_id'], json.dumps(job)))
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb) '
                     'ON CONFLICT (exam_id) DO UPDATE SET snapshot=EXCLUDED.snapshot',
                     (session['exam_id'], json.dumps(new_job)))
        conn.execute("INSERT INTO generation_job_outbox(job_id,event_type) VALUES (%s,'dispatch:1') "
                     'ON CONFLICT DO NOTHING', (new_job['job_id'],))
        blueprint = deepcopy(plan)
        blueprint.update(confirmed=True, confirmed_at=now, confirmed_by='teacher:source-choice-revision')
        draft_state = deepcopy(draft[1])
        draft_state['blueprint'] = blueprint
        conn.execute('UPDATE generation_exam_state SET version=version+1,state=%s::jsonb WHERE exam_id=%s',
                     (json.dumps(draft_state), session['exam_id']))
        workflow = deepcopy(state2.get('workflow') or {})
        for stale in ('render_fit_report', 'file_job_id', 'failure_reason', 'failed_stage',
                      'review_item_count', 'requires_teacher_review', 'authorization'):
            workflow.pop(stale, None)
        workflow.update(stage='generating', generation_job_id=new_job['job_id'], plan_id=plan['plan_id'],
                        authorized_spec_revision=job['spec_revision'],
                        summary='按原件明确的单选类型与修订后的材料组说明重新生成学生卷；旧任务与文件已归档。',
                        source_choice_revision={'request_key': key, 'request_hash': request_hash,
                            'previous_job_id': job['job_id'], 'new_job_id': new_job['job_id']})
        state2['workflow'] = workflow
        state2['task'] = {'id': new_job['job_id'], 'status': 'QUEUED', 'stage': 'generation', 'progress': None}
        cursor = conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,'
                              'updated_at=now() WHERE session_id=%s AND version=%s',
                              (json.dumps(state2), session_id, version))
        if cursor.rowcount != 1:
            raise WorkbenchConflict('会话版本已变化')
        conn.execute("UPDATE workbench_files SET file=jsonb_set(file,'{status}','\"STALE\"'::jsonb) "
                     "WHERE session_id=%s AND file->>'kind'='generated'", (session_id,))
    return new_job
