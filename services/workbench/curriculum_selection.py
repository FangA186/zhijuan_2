"""Versioned teacher selection, saved before upload without a model call."""
import copy
import json
from services.requirements.catalogue import digest
from .repository import WorkbenchRepository, WorkbenchConflict


def validate_saved(selection, repository=None):
    from services.curriculum.selection import resolve_selection
    try: items=[{k:b[k] for k in ('material_id','node_ids','catalogue_hash')} for b in selection['textbooks']]
    except (KeyError,TypeError) as exc: raise ValueError('教材选择快照结构无效') from exc
    rebuilt=resolve_selection(items,repository=repository)
    if rebuilt!=selection: raise ValueError('教材目录或勾选范围已变化，请重新选择确认')
    return rebuilt


def save_selection(sid, version, items, key, *, repository=None):
    if not key or len(key)>150: raise ValueError('需要有效Idempotency-Key')
    repo=repository or WorkbenchRepository()
    command='curriculum-selection:'+sid+':'+key
    request_hash=digest([sid,version,items])
    with repo.psycopg.connect(repo.dsn) as conn,conn.transaction():
        owner=conn.execute('SELECT exam_id FROM workbench_sessions WHERE session_id=%s',(sid,)).fetchone()
        if not owner: raise ValueError('工作会话不存在')
        for lock in (owner[0], 'workbench:'+sid):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(lock,))
        prior=conn.execute('SELECT result FROM workbench_commands WHERE command_id=%s',(command,)).fetchone()
        if prior:
            if prior[0].get('request_hash')!=request_hash: raise WorkbenchConflict('幂等键不能用于不同教材选择')
            return
        row=conn.execute('SELECT version,snapshot,exam_id FROM workbench_sessions WHERE session_id=%s FOR UPDATE',(sid,)).fetchone()
        if not row: raise ValueError('工作会话不存在')
        if row[0]!=version: raise WorkbenchConflict('会话已变化，请重新读取后保存教材')
        state=copy.deepcopy(row[1]); task=state.get('task') or {};workflow=state.get('workflow') or {}
        if task.get('status') in {'QUEUED','RUNNING','RECONCILING'} or workflow.get('stage') in {'planning','generating','rendering','reconciling'}:
            raise WorkbenchConflict('当前任务仍在执行或待核对，请先处理当前任务')
        active=conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_id'=%s AND snapshot->>'status' IN ('QUEUED','RUNNING','RECONCILING')",(task.get('id'),)).fetchone()
        if active: raise WorkbenchConflict('当前任务仍在执行或待核对')
        from services.curriculum.selection import resolve_selection
        selection=resolve_selection(items) if items else None
        previous=state.get('curriculum_selection')
        if previous!=selection:
            state.setdefault('curriculum_selection_history',[]).append({'selection':previous,'version':version})
            state['curriculum_selection']=selection
            if state.get('requirements_confirmation'):
                state.setdefault('requirements_confirmation_history',[]).append(state['requirements_confirmation'])
            state.pop('requirements_confirmation',None);state.pop('requirements_interpretation',None)
            if state.get('scope_prefill'):state['scope_prefill']={**state['scope_prefill'],'status':'STALE','result':None}
            for field in ('authorization','plan_id','generation_job_id','confirmed_template'):workflow.pop(field,None)
            workflow.update(stage='specification',summary='教材与勾选范围已保存，请分析材料并重新确认要求。')
            state['workflow']=workflow
            conn.execute("UPDATE workbench_files SET file=jsonb_set(file,'{status}','\"STALE\"'::jsonb) WHERE session_id=%s AND kind='generated'",(sid,))
            exam=conn.execute('SELECT state FROM generation_exam_state WHERE exam_id=%s FOR UPDATE',(row[2],)).fetchone()
            if exam:
                value=exam[0];value.update(validation={},adjudications={},template_selection=None)
                if value.get('spec'):
                    value['spec']=copy.deepcopy(value['spec'])
                    value['spec'].setdefault('taught_scope', {})['scope_confirmed']=False
                    value['spec_revision']=int(value.get('spec_revision',0))+1
                    conn.execute('INSERT INTO generation_exam_revisions(exam_id,spec_revision) VALUES (%s,%s) ON CONFLICT(exam_id) DO UPDATE SET spec_revision=EXCLUDED.spec_revision',(row[2],value['spec_revision']))
                if value.get('blueprint'):value['blueprint']['confirmed']=False
                conn.execute('UPDATE generation_exam_state SET state=%s::jsonb,version=version+1 WHERE exam_id=%s',(json.dumps(value),row[2]))
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s',(json.dumps(state,ensure_ascii=False),sid))
        conn.execute("INSERT INTO workbench_commands(command_id,session_id,target_version,status,result) VALUES (%s,%s,%s,'APPLIED',%s::jsonb)",(command,sid,version,json.dumps({'request_hash':request_hash})))
