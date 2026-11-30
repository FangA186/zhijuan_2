"""Read only acceptance DB job and outbox metadata; no output or credentials."""
import json
import os
from pathlib import Path
import sys
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[4]
sys.path.insert(0,str(ROOT))
from services.api import settings
import psycopg
from psycopg.conninfo import conninfo_to_dict,make_conninfo

OUT=Path(__file__).resolve().parent
params=conninfo_to_dict(os.environ['DATABASE_URL'])
assert params.get('host') in {'localhost','127.0.0.1'}
params['dbname']='zhijuan_dev08_acceptance_20260930'
with psycopg.connect(make_conninfo(**params)) as conn:
    conn.execute('SET TRANSACTION READ ONLY')
    database=conn.execute('SELECT current_database()').fetchone()[0]
    assert database==params['dbname']
    jobs=conn.execute("SELECT exam_id,snapshot->>'job_id',snapshot->>'job_kind',snapshot->>'status',snapshot->>'version',snapshot->>'spec_revision',md5(coalesce(snapshot->'run_refs','{}'::jsonb)::text) FROM generation_jobs ORDER BY exam_id").fetchall()
    outbox=conn.execute('SELECT count(*),count(*) FILTER(WHERE dispatched_at IS NULL) FROM generation_job_outbox').fetchone()
    tools=conn.execute('SELECT count(*) FROM exam_template_search_tool_calls').fetchone()[0]
    revision=conn.execute("SELECT spec_revision FROM generation_exam_revisions WHERE exam_id='current'").fetchone()[0]
r={'executor':'gpt-6-astra high','at':datetime.now(timezone.utc).isoformat(),'database':database,
   'jobs':[dict(zip(['exam_id','job_id','kind','status','version','spec_revision','run_refs_hash'],j)) for j in jobs],
   'outbox_total':outbox[0],'outbox_pending':outbox[1],'search_tool_call_count':tools,'current_spec_revision':revision}
path=OUT/sys.argv[1]
assert path.parent==OUT and not path.exists()
path.write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n')
print({k:v for k,v in r.items() if k!='jobs'}|{'job_count':len(jobs)})
