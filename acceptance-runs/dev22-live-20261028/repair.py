"""Authorized live repair contract probe with synthetic blueprint, not a user paper."""
import sys,os,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from tools.local_runtime import load_dotenv
load_dotenv()
from psycopg.conninfo import conninfo_to_dict,make_conninfo
p=conninfo_to_dict(os.environ['DATABASE_URL']);p['dbname']='zhijuan_dev22_ba708d25c2';os.environ['DATABASE_URL']=make_conninfo(**p)
from services.api.repositories import PostgresJobRepository
from services.requirements.planning_repair import repair_plan
from services.hermes_adapter.adapter import HermesDeepSeekAdapter
from tests.test_planner_agent import fixture
from uuid import uuid4
repo=PostgresJobRepository();spec,skeleton,candidate=fixture()
candidate['slots'][0]['knowledge_ids']=['不属于允许范围的合成测试考点']
jid='repair-live-'+uuid4().hex
job={'job_id':jid,'exam_id':'planning:'+jid,'target_exam_id':jid,'version':1,'status':'RUNNING','spec_snapshot':spec,'skeleton':skeleton}
with repo.psycopg.connect(repo.dsn) as db:
 db.execute('INSERT INTO generation_jobs(exam_id,snapshot) VALUES (%s,%s::jsonb)',(job['exam_id'],json.dumps(job)))
print('new_repair_job',jid,flush=True)
job,plan=repair_plan(repo,job,candidate,HermesDeepSeekAdapter(),lambda:False)
Path(__file__).with_name('repair-result.json').write_text(json.dumps({'job_id':jid,'status':job['status'],'repair':job.get('planning_repair'),'attempts':job.get('repair_attempts'),'validated_plan':plan},ensure_ascii=False,indent=2))
print('validated',plan is not None,'repair',job.get('planning_repair'),flush=True)
