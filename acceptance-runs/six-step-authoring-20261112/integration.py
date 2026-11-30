"""Real HTTP/SQL/dispatcher/worker chain in rollback; only model and textbook catalogue are fixtures."""
from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4
import json
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tools.local_runtime import load_dotenv
load_dotenv()
from services.draft_first.repository import DraftRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.new_session import insert_session
from services.api.routes.workbench_setup_routes import router
from services.api.routes.workbench_draft_routes import router as draft_router
from services.api.routes.workbench_routes import router as workbench_router
from services.draft_first.input import prepare_draft_input
from services.worker.jobs import run_job
from services.requirements.input import session_epoch

repo=DraftRepository();jobs=repo.jobs;wb=WorkbenchRepository(jobs);real=repo.psycopg
sid=str(uuid4());app=FastAPI();app.include_router(router);app.include_router(draft_router);app.include_router(workbench_router)
styles={'mode':'exclusive','items':[{'style':'life_context','label':'生活情景','description':'结合情景解决问题','percent':60},{'style':'direct_basics','label':'直接基础题','description':'直接考查基础','percent':40}]}
suggestion={'summary':'建议兼顾情景与直接考查','styles':styles}
values={'title':'六步流程合成测试','region':'厦门市','duration_minutes':60,'purpose':'formal','material_id':'synthetic-book',
        'taught_scope':{'topics':['合成范围']},'reference_question_policy':'layout_only','difficulty_level':'medium','paper_delivery':{'mode':'separate','answer_template_id':None,'combined_reference_id':None}}
material=SimpleNamespace(id='synthetic-book',is_visible=True,title='合成教材')
curriculum=SimpleNamespace(repo=SimpleNamespace(get_material_by_id=lambda _:material,get_chapter_tree=lambda _:[{'id':'unit-1','title':'合成范围','child_nodes':[]}]))
def prepare(session,request_values):return prepare_draft_input(session,request_values,curriculum=curriculum)
def node(id,kind,parent,order,text,label=None,refs=None):
    return dict(node_id=id,kind=kind,parent_id=parent,order=order,text=text,number_label=label,asset=None,source_refs=refs or [])
paper={'schema_version':1,'mode':'draft_first_v1','revision':1,'title':values['title'],'status':'EDITABLE_DRAFT','completeness_issues':[],
       'nodes':[node('s','section',None,0,'合成栏目')]}
for i in range(10):
    tag='life_context' if i<6 else 'direct_basics'
    paper['nodes'] += [node('q'+str(i),'question','s',i,'合成流程测试题：____',str(i+1),['question-style:'+tag]),node('a'+str(i),'answer_space','q'+str(i),0,'________________')]
class Runtime:
    def run(self,job,*args):
        role=job['active_request']['role']
        if role=='style_advisor':payload=suggestion
        elif role=='draft_author':
            mix=job['active_request']['payload']['spec']['question_styles']
            candidate=deepcopy(paper)
            if mix['items']:assert mix==styles
            else:
                for n in candidate['nodes']:n['source_refs']=[]
            payload={'paper':candidate,'scoring_intent':{'target_total_score_x100':None,'deferred_issues':[]}}
        else:raise AssertionError(role)
        return SimpleNamespace(status='SUCCEEDED',payload=deepcopy(payload),usage={},error_code=None)
with real.connect(repo.dsn) as conn:
 with conn.transaction(force_rollback=True):
    insert_session(conn,sid,sid,draft_first=True)
    state=repo._session(conn,sid)[2]
    state['structure']={'template_id':'synthetic','version':1,'header':{'title':'合成模板','duration_minutes':60,'total_score_x100':None},'layout':{},'sections':[{'id':'s','title':'合成栏目','questions':[]}],'unresolved':[]}
    conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',(json.dumps(state),sid))
    @contextmanager
    def connect(_):yield conn
    shared=SimpleNamespace(connect=connect)
    repo.psycopg=jobs.psycopg=wb.psycopg=shared
    def version():return repo._session(conn,sid)[1]
    def post(path,body,key):return client.post('/v1/workbench/sessions/'+sid+path,json=body,headers={'Idempotency-Key':key})
    with patch('services.api.routes.workbench_setup_routes.DraftRepository',return_value=repo), \
         patch('services.api.routes.workbench_setup_routes.WorkbenchRepository',return_value=wb), \
         patch('services.workbench.snapshot.WorkbenchRepository',return_value=wb), \
         patch('services.workbench.snapshot.PostgresJobRepository',return_value=jobs), \
         patch('services.api.routes.workbench_draft_routes.DraftRepository',return_value=repo), \
         patch('services.workbench.repository.WorkbenchRepository',return_value=wb), \
         patch('services.api.routes.workbench_setup_routes.prepare_draft_input',side_effect=prepare), \
         patch('services.workbench.execution_runtime.require_background'), \
         patch('services.draft_first.style_advice_worker.DraftRuntime',return_value=Runtime()), \
         patch('services.draft_first.worker.DraftRuntime',return_value=Runtime()), TestClient(app) as client:
        body={'target_version':version(),'text':'请根据教材生成试卷，偏情景但不要全部情景。','referenced_file_ids':[]}
        r=post('/preparation/requirements',body,'requirements');assert r.status_code==200,r.text
        assert not conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'session_id'=%s",(sid,)).fetchone()
        assert post('/preparation/requirements',body,'requirements').status_code==200
        old_entry=client.post('/v1/workbench/sessions/'+sid+'/draft-jobs',json={'target_version':version(),'values':values,'authorize_model':True},headers={'Idempotency-Key':'before-setup-legacy'})
        assert old_entry.status_code==409
        r=post('/preparation/settings',{'target_version':version(),'values':values},'settings');assert r.status_code==200,r.text
        setup=r.json()['setup'];setup_id=setup['setup_id'];assert setup['style_decision']=='unrestricted'
        assert not conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'session_id'=%s",(sid,)).fetchone()
        old_spec=repo._draft(conn,sid)[0]
        r=post('/preparation/style-advice',{'target_version':version(),'setup_id':setup_id,'prompt':'偏情景，保留基础题','authorize_model':True},'advice');assert r.status_code==202,r.text
        jid=r.json()['job_id'];assert repo.paper(sid)['setup']['style_decision']=='pending'
        projected=client.get('/v1/workbench/sessions/'+sid);assert projected.status_code==200,projected.text
        assert projected.json()['task']['kind']=='draft_style_advice'
        blocked=post('/preparation/generate',{'target_version':version(),'setup_id':setup_id,'authorize_model':True},'blocked');assert blocked.status_code==409,blocked.text
        run_job(jid,repository=jobs)
        assert repo.paper(sid)['setup']['advice']['status']=='COMPLETED'
        projected=client.get('/v1/workbench/sessions/'+sid);assert projected.status_code==200,projected.text
        assert projected.json()['task']['status']=='COMPLETED'
        blocked=post('/preparation/generate',{'target_version':version(),'setup_id':setup_id,'authorize_model':True},'still-pending');assert blocked.status_code==422
        r=post('/preparation/style-choice',{'target_version':version(),'setup_id':setup_id,'advice_job_id':jid,'styles':styles,'unrestricted':False},'adopt');assert r.status_code==200,r.text
        assert r.json()['setup']['accepted_styles']==styles
        edited=deepcopy(styles);edited['items'][0]['percent']=70;edited['items'][1]['percent']=30
        r=post('/preparation/style-advice',{'target_version':version(),'setup_id':setup_id,'prompt':'保留手动比例，调整说明','current_styles':edited,'authorize_model':True},'refine');assert r.status_code==202,r.text
        jid=r.json()['job_id'];assert jobs.get_by_job_id(jid)['input']['previous_suggestion']['styles']==edited
        run_job(jid,repository=jobs)
        r=post('/preparation/style-choice',{'target_version':version(),'setup_id':setup_id,'advice_job_id':jid,'styles':styles,'unrestricted':False},'adopt-refined');assert r.status_code==200,r.text
        print('PASS manual style edits reach refinement context without automatic adoption')
        start={'target_version':version(),'setup_id':setup_id,'authorize_model':True}
        r=post('/preparation/generate',start,'generate');assert r.status_code==202,r.text
        gid=r.json()['job_id'];assert repo._draft(conn,sid)[0]==old_spec,'new attempt must not rewrite old paper spec'
        replay=post('/preparation/generate',start,'generate');assert replay.status_code==202 and replay.json()['job_id']==gid
        run_job(gid,repository=jobs)
        projected=client.get('/v1/workbench/sessions/'+sid);assert projected.status_code==200,projected.text
        assert projected.json()['draft_first']['content_revision']==1
        current=repo.paper(sid)
        assert current['content']['revision']==1 and current['setup']['generated_content_revision']==1
        assert current['spec']['question_styles']==styles and current['question_style_report']['count_matches']
        assert current['question_style_report']['tagged_counts']=={'life_context':6,'direct_basics':4}
        print('PASS actual HTTP save requirements -> save settings -> queued advice -> worker -> adopt -> explicit generate -> author worker -> persisted paper and style counts')
        print('PASS no generation on send/save, pending advice blocked, generation replay same job, old spec preserved until success')
        changed={**values,'duration_minutes':75}
        r=post('/preparation/settings',{'target_version':version(),'values':changed},'new-settings');assert r.status_code==200,r.text
        fresh=r.json()['setup'];assert fresh['setup_id']!=setup_id and fresh['advice'] is None
        stale=post('/preparation/style-choice',{'target_version':version(),'setup_id':setup_id,'advice_job_id':jid,'styles':styles},'stale-choice');assert stale.status_code==409
        legacy=client.post('/v1/workbench/sessions/'+sid+'/draft-jobs',json={'target_version':version(),'values':values,'authorize_model':True},headers={'Idempotency-Key':'legacy'});assert legacy.status_code==409
        # A selected layout belongs to the old paper, not the new reference.
        mapping={'preferences':{'source':'reference_major_layout_v1','layout_status':'READY','layout_profile':{'source':{'template_id':'reference-A'},'layout_hash':'a'*64}},'compiled':None,'source':{'template_id':'reference-A'}}
        conn.execute("INSERT INTO draft_first_layout_bindings(session_id,revision,layout_revision,content_revision,structure_version,template_hashes,strategy,mapping,check_result,render_assets,binding_hash) VALUES(%s,1,1,1,1,'{}','reference_major_layout_v1',%s::jsonb,'PASS','[]',%s)",(sid,json.dumps(mapping),'a'*64))
        conn.execute('UPDATE draft_first_sessions SET binding_revision=1,layout_revision=1 WHERE session_id=%s',(sid,))
        assert repo.paper(sid)['spec']['layout_preferences']['layout_profile']['source']['template_id']=='reference-A'
        state=repo._session(conn,sid)[2];state['structure']['template_id']='reference-B';repo._save_state(conn,sid,state)
        r=post('/preparation/settings',{'target_version':version(),'values':changed},'reference-B-settings');assert r.status_code==200,r.text
        fresh=r.json()['setup']
        previous_spec=deepcopy(repo._draft(conn,sid)[0])
        r=post('/preparation/generate',{'target_version':version(),'setup_id':fresh['setup_id'],'authorize_model':True},'reference-B-generation');assert r.status_code==202,r.text
        assert repo._draft(conn,sid)[0]==previous_spec
        gid=r.json()['job_id'];run_job(gid,repository=jobs)
        current=repo.paper(sid);assert current['content']['revision']==2
        assert current['layout']['selected'] is None
        assert current['spec']['content_outline']['reference_template_id']=='reference-B'
        assert conn.execute('SELECT COUNT(*) FROM draft_first_layout_bindings WHERE session_id=%s',(sid,)).fetchone()[0]==1
        print('PASS successful regeneration clears selected layout A, preserves history and exposes reference B')
        stable_spec=deepcopy(repo._draft(conn,sid)[0])
        failed_values={**changed,'title':'合成失败的新标题'}
        r=post('/preparation/settings',{'target_version':version(),'values':failed_values},'failure-settings');assert r.status_code==200,r.text
        fresh=r.json()['setup']
        r=post('/preparation/generate',{'target_version':version(),'setup_id':fresh['setup_id'],'authorize_model':True},'failure-generation');assert r.status_code==202,r.text
        failed_job=jobs.get_by_job_id(r.json()['job_id']);failed_job=jobs.replace({**failed_job,'status':'RUNNING'},failed_job['version'])
        repo.finish_job(failed_job,'FAILED','合成模型故障')
        assert repo._draft(conn,sid)[0]==stable_spec and repo.paper(sid)['content']['revision']==2
        print('PASS failed regeneration preserves previous spec and content')
        r=post('/preparation/requirements',{'target_version':version(),'text':'把范围改为第二单元','referenced_file_ids':[]},'changed-requirements');assert r.status_code==200
        assert repo.paper(sid)['setup']['stale'] is True
        stale=post('/preparation/generate',{'target_version':version(),'setup_id':fresh['setup_id'],'authorize_model':True},'stale-source');assert stale.status_code==409
        print('PASS settings change clears suggestions, stale adoption/source blocked, legacy generation bypass blocked')
with real.connect(repo.dsn) as conn:assert conn.execute('SELECT 1 FROM workbench_sessions WHERE session_id=%s',(sid,)).fetchone() is None
print('PASS rollback removed only uncommitted synthetic session; no paid provider calls')
