"""Create one clearly named UI acceptance session; never modify the source session or queue model work."""
import copy,json,os,uuid
from pathlib import Path
import psycopg
from tools.local_runtime import load_dotenv
load_dotenv()
source='ef492a27-af84-5ab5-b9bf-21b9ac39e6c7';sid=str(uuid.uuid4());jid=str(uuid.uuid4());exam='ui-acceptance-'+sid
with psycopg.connect(os.environ['DATABASE_URL']) as db:
 state=copy.deepcopy(db.execute('select snapshot from workbench_sessions where session_id=%s',(source,)).fetchone()[0])
 spec,cr,sr=db.execute('select spec,content_revision,scoring_revision from draft_first_sessions where session_id=%s',(source,)).fetchone()
 job=copy.deepcopy(db.execute("select snapshot from generation_jobs where snapshot->>'session_id'=%s and snapshot->>'job_kind'='draft_layout' order by snapshot->>'created_at' desc limit 1",(source,)).fetchone()[0])
 assert job['status']=='COMPLETED' and job['result']['quality']['status']=='PASS'
 state.update(task=None,draft_first={'status':'EDITABLE_DRAFT','content_revision':cr,'scoring_revision':sr},draft_layout_job_id=jid)
 state['workflow_mode']='draft_first_v1'
 db.execute('insert into workbench_sessions(session_id,exam_id,title,snapshot) values(%s,%s,%s,%s::jsonb)',(sid,exam,'UI验收专用｜工作台20261107',json.dumps(state)))
 db.execute("insert into draft_first_sessions(session_id,mode,spec,content_revision,scoring_revision,legacy_snapshot) values(%s,'draft_first_v1',%s::jsonb,%s,%s,'{}'::jsonb)",(sid,json.dumps(spec),cr,sr))
 db.execute('insert into draft_first_content_revisions(session_id,revision,base_revision,document,content_hash,created_by) select %s,revision,base_revision,document,content_hash,%s from draft_first_content_revisions where session_id=%s and revision=%s',(sid,'ui_acceptance',source,cr))
 db.execute('insert into draft_first_scoring_revisions(session_id,revision,content_revision,plan,plan_hash,created_by) select %s,revision,content_revision,plan,plan_hash,%s from draft_first_scoring_revisions where session_id=%s and revision=%s',(sid,'ui_acceptance',source,sr))
 job.update(job_id=jid,session_id=sid,exam_id='draft-layout:'+jid)
 job['input']['session_id']=sid
 db.execute('insert into generation_jobs(exam_id,snapshot) values(%s,%s::jsonb)',(job['exam_id'],json.dumps(job)))
 # Copy only file metadata pointing to the already-authorized source; no teacher-answer artifacts.
 for kind,version,file in db.execute('select kind,version,file from workbench_files where session_id=%s',(source,)).fetchall():
  if kind!='original':continue
  fid=str(uuid.uuid4());file=copy.deepcopy(file);file.update(id=fid,session_id=sid,exam_id=exam)
  db.execute('insert into workbench_files(file_id,session_id,kind,version,file) values(%s,%s,%s,%s,%s::jsonb)',(fid,sid,kind,version,json.dumps(file)))
Path('acceptance-runs/workbench-dark-20261107/test-session.json').write_text(json.dumps({'session_id':sid,'layout_job_id':jid}))
print('Created isolated UI acceptance session',sid,'without outbox entry')
