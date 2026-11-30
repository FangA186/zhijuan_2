"""Save requirements and exam setup without invoking a model or replacing old papers."""
from copy import deepcopy
from uuid import uuid4
import json
from services.workbench.session_names import apply_paper_name
from .repository_base import now
from .setup_state import database_epoch, require_setup
from .question_styles import normalize_styles
from services.workbench.repository import WorkbenchConflict


class DraftSetupMixin:
    def save_requirements(self, sid, version, key, text, refs):
        command = 'draft-requirements:' + sid + ':' + key
        fingerprint = self.hash([sid,version,text,refs])
        with self.psycopg.connect(self.dsn) as conn, conn.transaction():
            self._lock(conn,sid)
            if self._prior(conn,sid,command,fingerprint): return
            row=self._session(conn,sid,lock=True)
            if row[1]!=version: raise WorkbenchConflict('会话已变化，请刷新后重新发送要求')
            self._assert_idle(conn,row[2]); self._draft(conn,sid)
            files=[r[0] for r in conn.execute('SELECT file FROM workbench_files WHERE session_id=%s',(sid,)).fetchall()]
            valid={f['id'] for f in files if f.get('kind')=='original' and f.get('status')=='READY'}
            if len(refs)!=len(set(refs)) or set(refs)-valid: raise ValueError('引用文件不属于当前会话或尚未就绪')
            prev_id=row[2].get('requirements_message_id')
            if prev_id:
                prev_row=conn.execute('SELECT message FROM workbench_messages WHERE session_id=%s AND message_id=%s',(sid,prev_id)).fetchone()
                prev_msg=prev_row[0] if prev_row and isinstance(prev_row[0],dict) else None
                if prev_msg and (prev_msg.get('text') or '').strip()==text.strip() and list(prev_msg.get('attachments') or [])==list(refs):
                    self._command(conn,command,sid,version,fingerprint,{'saved':True,'unchanged':True})
                    return
            mid='draft-requirements:'+key
            message={'id':mid,'role':'user','text':text,'created_at':now(),'attachments':refs,
                     'execution':{'status':'APPLIED','summary':'命题要求已保存，请继续考试设置；尚未开始出题','version':version+1}}
            if refs:
                from services.workbench.file_reference_admission import resolve_existing_references
                message['file_references']=resolve_existing_references(conn,sid,refs)
            conn.execute('INSERT INTO workbench_messages(message_id,session_id,target_version,request_hash,message) VALUES(%s,%s,%s,%s,%s::jsonb)',
                         (mid,sid,version,fingerprint,json.dumps(message,ensure_ascii=False)))
            state=deepcopy(row[2]);state['requirements_submitted']=True;state['requirements_message_id']=mid
            self._save_state(conn,sid,state);self._command(conn,command,sid,version,fingerprint,{'saved':True})

    def save_setup(self,sid,version,key,frozen):
        from services.requirements.source_state import assert_source_state
        command='draft-setup:'+sid+':'+key
        values={k:deepcopy(v) for k,v in frozen['values'].items() if k!='question_styles'}
        fingerprint=self.hash([sid,version,values,frozen['epoch']])
        with self.psycopg.connect(self.dsn) as conn,conn.transaction():
            self._lock(conn,sid)
            if self._prior(conn,sid,command,fingerprint):return
            row=self._session(conn,sid,lock=True)
            if row[1]!=version:raise WorkbenchConflict('会话已变化，请重新保存考试设置')
            self._assert_idle(conn,row[2]);self._draft(conn,sid)
            assert_source_state(conn,frozen)
            state=deepcopy(row[2])
            name_changed = apply_paper_name(state, values.get('title'))
            previous=state.get('draft_setup') or {}
            source_epoch=database_epoch(conn,sid,state,values)
            if previous.get('values')==values and previous.get('source_epoch')==source_epoch and previous.get('source_state')==frozen['source_state']:
                if name_changed:
                    self._save_state(conn, sid, state)
                self._command(conn,command,sid,version,fingerprint,{'saved':True});return
            state['draft_setup']={'setup_id':str(uuid4()),'values':values,'saved_at':now(),
                'source_epoch':source_epoch,'source_state':deepcopy(frozen['source_state']),
                'style_decision':'unrestricted','accepted_styles':{'mode':'exclusive','items':[]},'advice':None,
                'generation_job_id':None,'generated_content_revision':None}
            from .guidance_values import remember_form
            remember_form(state,values)
            self._save_state(conn,sid,state);self._command(conn,command,sid,version,fingerprint,{'saved':True})

    def choose_styles(self,sid,version,key,setup_id,job_id,styles,unrestricted):
        command='draft-style-choice:'+sid+':'+key
        fingerprint=self.hash([sid,version,setup_id,job_id,styles,unrestricted])
        with self.psycopg.connect(self.dsn) as conn,conn.transaction():
            self._lock(conn,sid)
            if self._prior(conn,sid,command,fingerprint):return
            row=self._session(conn,sid,lock=True)
            if row[1]!=version:raise WorkbenchConflict('会话已变化，请重新核对风格建议')
            self._assert_idle(conn,row[2]);state=deepcopy(row[2]);setup=require_setup(conn,sid,state,setup_id)
            advice=setup.get('advice') or {}
            if not unrestricted and (advice.get('job_id')!=job_id or advice.get('status')!='COMPLETED'):
                raise WorkbenchConflict('风格建议未就绪或已过期，请重新读取')
            setup['accepted_styles']=normalize_styles(None if unrestricted else styles)
            setup['style_decision']='unrestricted' if unrestricted else 'adopted'
            setup['accepted_advice_id']=None if unrestricted else job_id
            if unrestricted:setup['advice']=None
            self._save_state(conn,sid,state);self._command(conn,command,sid,version,fingerprint,{'saved':True})
