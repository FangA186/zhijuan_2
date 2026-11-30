"""Durable style suggestions; they never become generation preferences automatically."""
from copy import deepcopy
from uuid import uuid4
from .repository_base import now
from .setup_state import require_setup, database_epoch
from .question_styles import normalize_styles
from services.workbench.repository import WorkbenchConflict


class DraftStyleAdviceMixin:
    def admit_style_advice(self,sid,version,key,setup_id,prompt,current_styles=None):
        command='draft-style-advice:'+sid+':'+key
        current_styles=normalize_styles(current_styles) if current_styles is not None else None
        identity=[sid,version,setup_id,prompt]
        if current_styles is not None:identity.append(current_styles)
        fingerprint=self.hash(identity)
        with self.psycopg.connect(self.dsn) as conn,conn.transaction():
            self._lock(conn,sid)
            prior=self._prior(conn,sid,command,fingerprint)
            if prior:return prior['job_id']
            row=self._session(conn,sid,lock=True)
            if row[1]!=version:raise WorkbenchConflict('会话已变化，请重新读取后获取建议')
            self._assert_idle(conn,row[2]);state=deepcopy(row[2]);setup=require_setup(conn,sid,state,setup_id)
            values=setup['values'];selection=state.get('curriculum_selection') or {}
            context={k:values.get(k) for k in ('title','region','duration_minutes','purpose','difficulty_level','difficulty_distribution','content_requirements')}
            latest_text=conn.execute("SELECT message->>'text' FROM workbench_messages WHERE session_id=%s AND message->>'role'='user' ORDER BY created_at DESC,message_id DESC LIMIT 1",(sid,)).fetchone()
            context['teacher_requirements']=latest_text[0] if latest_text else ''
            context['textbooks']=[{'title':b['title'],'selected_units':b.get('selected_units',[])} for b in selection.get('textbooks',[])]
            jid=str(uuid4())
            job={'job_id':jid,'exam_id':'draft-style:'+jid,'target_exam_id':row[0],'session_id':sid,
                 'job_kind':'draft_style_advice','status':'QUEUED','stage':'style_advice','version':1,
                 'created_at':now(),'updated_at':now(),'started_at':None,'attempts':[],'usage':{},
                 'input':{'setup_id':setup_id,'source_epoch':setup['source_epoch'],'preference':prompt,'exam_settings':context,
                          'previous_suggestion':({'summary':'教师正在调整的搭配','styles':current_styles} if current_styles is not None else {'summary':'教师已采用的搭配','styles':setup['accepted_styles']} if setup.get('style_decision')=='adopted' else (setup.get('advice') or {}).get('suggestion'))}}
            self._insert_job(conn,job)
            setup['advice']={'job_id':jid,'status':'QUEUED','prompt':prompt,'suggestion':None,'error':None}
            setup['style_decision']='pending'
            state['task']={'id':jid,'status':'QUEUED','stage':'style_advice'}
            self._save_state(conn,sid,state);self._command(conn,command,sid,version,fingerprint,{'job_id':jid})
            return jid

    def finish_style_advice(self,job,status,error=None,suggestion=None):
        with self.psycopg.connect(self.dsn) as conn,conn.transaction():
            self._lock(conn,job['session_id'])
            latest=conn.execute('SELECT snapshot FROM generation_jobs WHERE exam_id=%s FOR UPDATE',(job['exam_id'],)).fetchone()[0]
            if latest['status']!='RUNNING' or latest.get('stop_requested') or latest.get('control_interrupt'):return
            row=self._session(conn,job['session_id'],lock=True);state=deepcopy(row[2]);setup=state.get('draft_setup') or {}
            if setup.get('setup_id')!=job['input']['setup_id'] or setup.get('source_epoch')!=database_epoch(conn,job['session_id'],state):
                status,error,suggestion='FAILED','材料或考试设置已变化，建议未应用，请重新保存设置',None
            if suggestion:
                suggestion={**suggestion,'styles':normalize_styles(suggestion['styles'])}
            latest.update(status=status,stage='completed' if status=='COMPLETED' else 'style_advice',error=error,result=suggestion)
            self._set_job(conn,latest)
            if (setup.get('advice') or {}).get('job_id')==job['job_id']:
                setup['advice'].update(status=status,error=error,suggestion=suggestion)
            if (state.get('task') or {}).get('id')==job['job_id']:
                state['task']={'id':job['job_id'],'status':status,'stage':'style_advice'}
            self._save_state(conn,job['session_id'],state)
