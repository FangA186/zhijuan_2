"""Teacher actions for repair proposals; no historical failed run is re-executed."""
import copy
import json
from uuid import uuid4
from services.workbench.repository import WorkbenchRepository, WorkbenchConflict
from .repository import RequirementsRepository, now
from .input import prepare_input
from .validation import validate_proposal
from .catalogue import digest


def review_repair_proposal(sid, version, planning_id, key, *, repository=None):
    repo = repository or RequirementsRepository()
    session, planning = repo.session(sid), repo.jobs.get_by_job_id(planning_id)
    if not session or not planning or planning.get('target_exam_id') != session['exam_id']:
        raise ValueError('规划修复不属于当前会话')
    if planning['status'] != 'PAUSED' or (planning.get('planning_repair') or {}).get('status') != 'NEEDS_CONFIRMATION':
        raise ValueError('没有可确认的规划修复建议')
    proposal = (planning.get('planning_repair') or {}).get('proposal')
    if not isinstance(proposal, dict): raise ValueError('请按提示修改上方要求并重新理解，当前没有完整候选')
    confirmed = session['state'].get('requirements_confirmation') or {}
    if not confirmed: raise ValueError('原需求确认不存在')
    frozen = prepare_input(session, confirmed['values'])
    checked = validate_proposal(proposal, frozen['sources'], frozen['catalogue'], frozen['structure'], frozen['values']['total_score_x100'])
    command = 'repair-proposal:' + sid + ':' + key
    with repo.jobs.psycopg.connect(repo.jobs.dsn) as conn, conn.transaction():
        conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('workbench:' + sid,))
        prior = conn.execute('SELECT result FROM workbench_commands WHERE command_id=%s', (command,)).fetchone()
        signature = digest([version, planning_id, proposal])
        if prior:
            if prior[0]['request_hash'] != signature: raise WorkbenchConflict('请求键已用于其他修复建议')
            return
        row = conn.execute('SELECT version,snapshot FROM workbench_sessions WHERE session_id=%s FOR UPDATE', (sid,)).fetchone()
        if not row or row[0] != version: raise WorkbenchConflict('会话已变化')
        state = copy.deepcopy(row[1])
        if (state.get('workflow') or {}).get('plan_id') != planning_id: raise WorkbenchConflict('当前规划已变化')
        jid = str(uuid4())
        job = {'job_id':jid,'exam_id':'requirements:'+jid,'job_kind':'requirements_interpretation','target_exam_id':session['exam_id'],
               'session_id':sid,'version':1,'status':'PAUSED','created_at':now(),'updated_at':now(),'input':frozen,
               'paused_reason':'REVIEW_REQUIRED','review_pending':proposal,'review_checked':checked,
               'semantic_reviews':[],'chunks':[],'usage':{},'error':'修复建议需独立AI语义复核；若同意改变原要求，请先修改原文。',
               'result':{'proposal':proposal,**checked},'attempts':[], 'budget_enabled':confirmed.get('budget_enabled',False),
               'parent_job_id':planning_id,'previous_confirmation':confirmed}
        conn.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)', (job['exam_id'],json.dumps(job)))
        state['requirements_interpretation']={'job_id':jid,'status':'PAUSED'}
        state['task']={'id':jid,'status':'PAUSED','stage':'requirements'}
        workflow=state.get('workflow') or {};workflow.pop('authorization',None)
        workflow.update(stage='specification',summary='规划修复建议已准备，需独立语义复核后才能确认。')
        state['workflow']=workflow
        conn.execute('UPDATE workbench_sessions SET version=version+1,snapshot=%s::jsonb,updated_at=now() WHERE session_id=%s',(json.dumps(state),sid))
        conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES (%s,%s,%s,'APPLIED',%s::jsonb)",
                     (command,sid,version,json.dumps({'request_hash':signature,'job_id':jid})))
