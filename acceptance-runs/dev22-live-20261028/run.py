"""Authorized new live smoke run; isolated synthetic DB, real Hermes route."""
import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.local_runtime import load_dotenv
load_dotenv()
from psycopg.conninfo import conninfo_to_dict,make_conninfo
p=conninfo_to_dict(os.environ['DATABASE_URL']);p['dbname']='zhijuan_dev22_ba708d25c2'
os.environ['DATABASE_URL']=make_conninfo(**p)
from services.api.repositories import PostgresJobRepository
from services.requirements.repository import RequirementsRepository
from services.requirements.input import prepare_input
from services.requirements.worker import run_interpretation
from services.requirements.confirmation import confirm
from services.requirements.catalogue import digest
from services.curriculum import curriculum_service as c
from tests.requirements_fixture import fixture
from uuid import uuid4
out=Path(__file__).parent
repo=RequirementsRepository(PostgresJobRepository())
sid='live-dev22-'+uuid4().hex
m=next(m for m in c.repo.get_all_materials() if m.is_visible and m.subject_name=='语文' and m.grade_name=='高二' and '上册' in m.term_name)
values={'title':'AI接入测试卷','subject_label':m.subject_name,'grade_label':m.grade_name,'textbook':m.title,'module':m.term_name,'material_id':m.id,'region':'广东省深圳市','purpose':'practice','duration_minutes':20,'total_score_x100':200,'taught_scope':{'topics':['本册第四单元除外，其他单元可以考查。保持两道题及每题一分，仅用于接入测试。'],'scope_confirmed':False}}
with repo.jobs.psycopg.connect(repo.jobs.dsn) as db:
 db.execute('INSERT INTO workbench_sessions(session_id,exam_id,title,snapshot) VALUES (%s,%s,%s,%s::jsonb)',(sid,sid,'AI接入测试',json.dumps({'structure':fixture()[2]})))
frozen=prepare_input(repo.session(sid),values)
jid=repo.admit(sid,1,'new-authorized-test',frozen,None)
(out/'identity.json').write_text(json.dumps({'session_id':sid,'job_id':jid}))
print('new_live_job',jid,flush=True)
run_interpretation(jid,repository=repo.jobs)
job=repo.jobs.get_by_job_id(jid)
summary={k:job.get(k) for k in ['status','error','attempts','usage','validation_error','result']}
(out/'interpretation-result.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2))
print('terminal',job['status'],'questions',(job.get('result') or {}).get('questions'),flush=True)
if job['status']=='COMPLETED' and not job['result'].get('questions'):
 session=repo.session(sid)
 result=confirm(sid,session['version'],jid,digest(job['result']['proposal']),values,'authorized-test-confirm',repository=repo)
 print('confirmation',result['state']['requirements_confirmation']['status'],flush=True)
 (out/'confirmation.json').write_text(json.dumps({'status':'CONFIRMED','scope':result['state']['requirements_confirmation']['scope']},ensure_ascii=False,indent=2))
