"""Read-only stage history, independent of whichever job is currently selected."""
import json
from pathlib import Path
import httpx
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
OUT=Path(__file__).resolve().parent
repo=PostgresJobRepository();client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False)
results=[]
for case in json.loads((OUT/'scoped-matrix.json').read_text()):
    sid=case['session_id'];snapshot=client.get('/v1/workbench/sessions/'+sid).json()
    with repo.psycopg.connect(repo.dsn) as db:
        rows=db.execute("select snapshot from generation_jobs where snapshot->>'workbench_session_id'=%s or snapshot->>'session_id'=%s or snapshot->>'target_exam_id'=%s or snapshot->>'exam_id'=%s order by snapshot->>'created_at'",(sid,sid,snapshot['exam_id'],snapshot['exam_id'])).fetchall()
    history=[]
    for row in rows:
        job=row[0]
        kind='native_binding' if job.get('native_bootstrap') else job.get('job_kind')
        history.append({'job_id':job['job_id'],'kind':kind,'status':job['status'],
            'error_code':job.get('error_code'),'run_id':job.get('hermes_run_id'),
            'started_at':job.get('started_at'),'updated_at':job.get('updated_at'),
            'usage_status':job.get('usage_status')})
    result={'case':case['case'],'name':case['name'],'session_id':sid,
            'structure_retained':bool(snapshot.get('structure')),
            'stages':snapshot.get('processing_stages'),'history':history,
            'files':[{'id':f['id'],'kind':f.get('kind'),'status':f.get('status')} for f in snapshot.get('files',[])]}
    results.append(result)
    print(case['case'],[(h['kind'],h['status']) for h in history],flush=True)
(OUT/'stage-history.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
