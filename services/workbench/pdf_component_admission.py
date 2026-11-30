"""CAS save of server-prepared PDF metadata; no plan or old job is overwritten."""
from copy import deepcopy
import json
from services.api.repositories import PostgresJobRepository
from .repository import WorkbenchRepository,WorkbenchConflict
from .pdf_component_workflow import freeze_pdf_components
from .plan_resume_guard import digest


def save_prepared_pdf_components(session_id,version,key,prepared,*,repository=None):
    repo=repository or PostgresJobRepository();session=WorkbenchRepository(repo).get(session_id)
    if not session:raise ValueError('工作会话不存在')
    previous=session['state'].get('pdf_component_template') or {}
    if previous.get('request_key')==key:
        if previous.get('request_digest')!=digest(prepared):raise ValueError('Idempotency-Key冲突')
        return previous
    if session['version']!=version:raise WorkbenchConflict('会话已变化')
    if session['state'].get('workflow',{}).get('stage') in {'generating','rendering','reconciling'}:
        raise ValueError('当前任务执行中，不能更换版式')
    state=deepcopy(session['state']);record=deepcopy(prepared)
    record.update(request_key=key,request_digest=digest(prepared));state['pdf_component_template']=record
    with repo.psycopg.connect(repo.dsn) as conn,conn.transaction():
        for lock in (session['exam_id'],'workbench:'+session_id):
            conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))',(lock,))
        row=conn.execute('SELECT version,snapshot,exam_id FROM workbench_sessions WHERE session_id=%s FOR UPDATE',(session_id,)).fetchone()
        source=conn.execute('SELECT source_bundle FROM exam_template_document_sources WHERE template_id=%s FOR SHARE',
            (state['structure']['template_id'],)).fetchone()
        job=conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR SHARE',(session['exam_id'],)).fetchone()
        if (not row or row[0]!=version or row[1]!=session['state'] or row[2]!=session['exam_id'] or not source):
            raise WorkbenchConflict('会话或原件已变化')
        if job:raise ValueError('已有出题任务，不能覆盖其冻结版式')
        freeze_pdf_components(state,source[0])
        if previous:state.setdefault('pdf_component_history',[]).append(previous)
        conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb,version=version+1,updated_at=now() WHERE session_id=%s AND version=%s',
            (json.dumps(state),session_id,version))
    return record
