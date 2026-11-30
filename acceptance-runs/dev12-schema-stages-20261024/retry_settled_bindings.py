"""New attempts only for exact server-approved, settled/no-call terminal failures."""
import json
from pathlib import Path
import httpx
OUT=Path(__file__).resolve().parent
client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False,timeout=60)
path=OUT/'settled-binding-retries.json';rows=json.loads(path.read_text()) if path.exists() else []
for case in json.loads((OUT/'binding-trials.json').read_text()):
    if case['case'] not in (1,3) or any(r['case']==case['case'] for r in rows):continue
    sid=case['session_id'];s=client.get('/v1/workbench/sessions/'+sid).json()
    assert s['task']['status']=='FAILED' and s['native_binding']['can_retry']
    assert s['structure']==case['structure_before']
    row={'case':case['case'],'session_id':sid,'prior_job_id':s['task']['id'],'status':'ADMISSION_STARTED'}
    rows.append(row);path.write_text(json.dumps(rows,indent=2))
    r=client.post('/v1/workbench/sessions/'+sid+'/native-binding',
        headers={'If-Match':str(s['version']),'Idempotency-Key':f'schema-stages-deadline-repair-{case["case"]}'},json={'authorize_model':True})
    row.update(http_status=r.status_code,status='ADMITTED' if r.is_success else 'REJECTED')
    if r.is_success:row['job_id']=r.json()['task']['id']
    else:row['detail']=r.json().get('detail')
    path.write_text(json.dumps(rows,indent=2));print(row['case'],row['status'],flush=True)
