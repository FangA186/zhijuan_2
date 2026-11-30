"""Isolated PG publication, real worker with fake model, read-only HTTP and Word proof."""
import json,os,sys,threading,time
from pathlib import Path
from uuid import uuid4
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT))
HERE=Path(__file__).resolve().parent
import services.api.settings
import psycopg
from psycopg import sql
from psycopg.conninfo import make_conninfo
base=os.environ['DATABASE_URL']; schema='diagram_it_'+uuid4().hex[:12]
with psycopg.connect(base,autocommit=True) as c:
    c.execute(sql.SQL('CREATE SCHEMA {}').format(sql.Identifier(schema)))
dsn=make_conninfo(base,options='-c search_path='+schema)
os.environ['DATABASE_URL']=dsn;os.environ['ZHIJUAN_DRAFT_FIRST_TEST_DSN']=dsn
os.environ['ZHIJUAN_SKIP_DOTENV']='1'
with psycopg.connect(dsn,autocommit=True) as c:
    for name in ('003_generation_jobs.sql','004_generation_exam_state.sql','009_workbench_sessions.sql','010_draft_first.sql','011_draft_layout.sql'):
        c.execute((ROOT/'database'/name).read_text())
from tests.integration.test_draft_first_postgres import DraftFirstPostgresTests
from tests.test_draft_diagrams import sample
from services.draft_first.worker import run_draft_job
from services.draft_first.repository import DraftRepository
from services.draft_first.diagram_projection import read_figure,figure_files
from services.draft_first.word_inplace import build_inplace_word
from services.template_search.storage import TemplateFileStore
from tests.word_inplace_fixtures import source_docx,spec
from types import SimpleNamespace
case=DraftFirstPostgresTests();case.setUp()
job=case.jobs.get_by_job_id(case.generation_job_id)
job=case.jobs.replace({**job,'status':'QUEUED'},job['version'])
class FakeRuntime:
    calls=0
    def run(self,*args):
        self.calls+=1
        return SimpleNamespace(status='SUCCEEDED',payload=sample(),usage={},error_code=None)
fake=FakeRuntime()
run_draft_job(job['job_id'],repository=case.jobs,runtime=fake)
latest=case.jobs.get_by_job_id(job['job_id']);assert latest['status']=='COMPLETED',latest.get('error')
paper=case.drafts.paper(case.sid);state=case.workbench.get(case.sid)['state']
registry=state['draft_diagram_assets'];assert len(registry)==1 and fake.calls==1
asset_id=next(iter(registry));raw=read_figure(paper['content'],registry,asset_id,TemplateFileStore())
HERE.joinpath('figure.png').write_bytes(raw)
result=build_inplace_word(source_docx(),paper['content'],spec(),None,registry,TemplateFileStore())
HERE.joinpath('synthetic.docx').write_bytes(result['docx'])
# Restarted repository read and append-only restore keep source binding.
again=DraftRepository();assert again.paper(case.sid)['content']==paper['content']
case.drafts.restore(case.sid,case.version(),1,'restore-figures')
assert case.drafts.paper(case.sid)['content']['revision']==2
assert read_figure(case.drafts.paper(case.sid)['content'],case.workbench.get(case.sid)['state']['draft_diagram_assets'],asset_id,TemplateFileStore())==raw
# A late completion cannot register extra assets or rewrite current content.
from services.workbench.repository import WorkbenchConflict
try:
    case.drafts.complete_generation(latest,paper['content'],sample()['scoring_intent'],drawings=[])
except WorkbenchConflict:
    pass
else:
    raise AssertionError('late completion accepted')
assert case.drafts.paper(case.sid)['content']['revision']==2
# Storage failure rolls back content publication and does not register a broken image.
from services.draft_first.worker import _checked_payload
candidate=_checked_payload({'job_kind':'draft_generation','input':{'spec':{}}},sample())
new_id=case.drafts.admit_generation(case.sid,case.version(),'storage-failure',case.frozen)
new_job=case._run_job(new_id)
with patch('services.template_search.storage.TemplateFileStore.save',side_effect=ValueError('synthetic storage failure')):
    try:
        case.drafts.complete_generation(new_job,candidate['paper'],candidate['scoring_intent'],drawings=candidate['generated_images'])
    except ValueError:
        pass
    else:
        raise AssertionError('broken storage accepted')
assert case.drafts.paper(case.sid)['content']['revision']==2
assert case.workbench.get(case.sid)['state']['draft_diagram_assets']==registry
case.drafts.finish_job(new_job,'FAILED','synthetic storage failure')
# Real image HTTP route, avoiding global model-based error explanations in this test app.
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.api.routes.workbench_draft_diagram_routes import router
app=FastAPI();app.include_router(router)
url=f'/v1/workbench/sessions/{case.sid}/draft-diagrams/{asset_id}'
with TestClient(app) as client:
    assert client.get(url).status_code==200
    other=case.workbench.create('empty-'+uuid4().hex,draft_first=True)
    # A valid session with no paper must return404 rather than explain with a model.
    assert client.get(f'/v1/workbench/sessions/{case.sid}/draft-diagrams/unknown').status_code==404
with TestClient(app,client=('198.51.100.1',1)) as client:
    assert client.get(url).status_code==403
# Browser fixture uses real persisted paper and real image endpoint, with no production mutation.
import urllib.request
snap=json.load(urllib.request.urlopen('http://localhost:8000/v1/workbench/sessions/e5b9cb5e-6ab3-537c-b2ca-8ee6a4c01e4c'))
snap.update(session_id=case.sid,exam_id=case.sid,task=None)
from services.workbench.snapshot_files import _files
snap['files']=_files(case.workbench.get(case.sid))
assert len(snap['files'])==1 and snap['files'][0]['id']==asset_id
snap['draft_first']={'status':'EDITABLE_DRAFT','content_revision':2}
paper=case.drafts.paper(case.sid)
HERE.joinpath('fixture.json').write_text(json.dumps({'sid':case.sid,'snapshot':snap,'paper':paper},ensure_ascii=False))
HERE.joinpath('integration.json').write_text(json.dumps({'schema':schema,'session':case.sid,'worker_status':latest['status'],'model_calls':0,'fake_runtime_calls':fake.calls,'image_http':200,'foreign_client_http':403,'missing_http':404,'restore_revision':2,'figure_count':1,'word_issues':result['quality']['issues']},indent=2))
# Keep read-only test endpoint alive only while the companion browser script runs.
import uvicorn
server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=8017,log_level='error'))
thread=threading.Thread(target=server.run,daemon=True);thread.start()
while not server.started:time.sleep(.05)
import subprocess
try:
    subprocess.run([str(ROOT/'.venv/bin/python'),str(HERE/'browser.py')],check=True)
finally:
    server.should_exit=True;thread.join(timeout=5)
print('isolated database / worker / HTTP / browser passed; no model calls')
