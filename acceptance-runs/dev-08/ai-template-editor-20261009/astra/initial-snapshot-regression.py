import os,json,hashlib
from pathlib import Path
from psycopg.conninfo import conninfo_to_dict,make_conninfo
import psycopg
from services.api import settings
out=Path(__file__).parent;p=conninfo_to_dict(os.environ['DATABASE_URL']);assert p.get('host') in ('localhost','127.0.0.1');p['dbname']='zhijuan_dev08_acceptance_20260930'
results=[]
with psycopg.connect(make_conninfo(**p)) as c:
 c.execute('set transaction read only');assert c.execute('select current_database()').fetchone()[0]==p['dbname']
 for jid,name in [('04aa795d-7f68-43e0-be2a-00cec1694d2d','main-pro-v3-snapshot.json'),('27b846e0-62be-4411-a0b1-13c63aba6507','long-pro-output.json')]:
  old=json.loads((out/name).read_text());job=c.execute("select snapshot from generation_jobs where snapshot->>'job_id'=%s",(jid,)).fetchone()[0];initial=job['initial_parse_result'];cur=c.execute('select draft_version,confirmed_template_version from exam_template_document_drafts where template_id=%s',(job['template_id'],)).fetchone()
  results.append({'job_id':jid,'initial_version':initial['draft_version'],'initial_document_equals_independent_pre_edit_snapshot':initial['document']==old['draft']['document'],'private_keys':sorted(initial['private']),'initial_source_revision':initial['source_revision'],'current_draft_version':cur[0],'confirmed_template_version':cur[1]})
(out/'initial-snapshot-regression.json').write_text(json.dumps(results,ensure_ascii=False,indent=2));print(json.dumps(results,indent=2))
