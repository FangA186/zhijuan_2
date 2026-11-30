import os,json,hashlib,urllib.request
from pathlib import Path
from psycopg.conninfo import conninfo_to_dict,make_conninfo
from psycopg.types.json import Jsonb
import psycopg
from services.api import settings
out=Path(__file__).parent
base=json.loads((out/'primary-teacher-before-baseline.json').read_text())
conf=json.loads((out/'primary-confirmation.json').read_text())['result']
p=conninfo_to_dict(os.environ['DATABASE_URL']);assert p.get('host') in ('localhost','127.0.0.1');p['dbname']='zhijuan_dev08_acceptance_20260930'
with psycopg.connect(make_conninfo(**p)) as c:
 assert c.execute('select current_database()').fetchone()[0]==p['dbname']
 row=c.execute("select selection_key,confirmation_id,snapshot from exam_template_current_selection where selection_key='current' for update").fetchone()
 owned=row[1]==conf['confirmation_id'] and row[2]['template_id']==conf['template_id']
 restored=False
 if owned:
  old=base['selection']
  cur=c.execute('update exam_template_current_selection set confirmation_id=%s,snapshot=%s where selection_key=%s and confirmation_id=%s and snapshot=%s',(old[1],Jsonb(old[2]),old[0],row[1],Jsonb(row[2])))
  restored=cur.rowcount==1
 job=c.execute("select snapshot from generation_jobs where exam_id='current'").fetchone()
 samejob=list(job)==base['current_job']
req=urllib.request.urlopen('http://127.0.0.1:8018/v1/exams/current/spec');spec=json.load(req)
samespec=spec==base['spec']
projection=conf['structure_projection'];slots=[q for s in projection['sections'] for q in s['slots']]
forbidden=[]
def walk(v):
 if isinstance(v,dict):
  for k,x in v.items():
   if k in {'blocks','answers','answer','source_ids','source_anchor','asset_id','text','latex','rows'}:forbidden.append(k)
   walk(x)
 elif isinstance(v,list):
  for x in v:walk(x)
walk(projection)
res={'database':p['dbname'],'test_template_id':conf['template_id'],'confirmation_id':conf['confirmation_id'],'draft_version':conf['draft_version'],'test_owned_before_restore':owned,'selection_restored':restored,'current_job_unchanged':samejob,'server_spec_unchanged':samespec,'server_spec_etag':req.headers.get('ETag'),'baseline_spec_etag':base['spec_etag'],'section_count':len(projection['sections']),'scoring_leaf_count':len(slots),'score_x100':sum(q['score_x100'] for q in slots),'projection_forbidden_keys':forbidden}
(out/'primary-confirmation-audit-restoration.json').write_text(json.dumps(res,ensure_ascii=False,indent=2));print(json.dumps(res,ensure_ascii=False,indent=2))
