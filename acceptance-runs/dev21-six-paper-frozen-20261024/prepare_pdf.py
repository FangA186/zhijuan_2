import json
from pathlib import Path
import httpx
OUT=Path(__file__).resolve().parent
client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False,timeout=60)
path=OUT/'pdf-layout-trials.json'
rows=json.loads(path.read_text()) if path.exists() else []
for case in json.loads((OUT/'scoped-matrix.json').read_text())[4:]:
    if any(r['case']==case['case'] for r in rows):continue
    sid=case['session_id'];s=client.get('/v1/workbench/sessions/'+sid).json()
    if not s.get('structure'):continue
    r={'case':case['case'],'session_id':sid,'status':'ADMISSION_STARTED'}
    rows.append(r);path.write_text(json.dumps(rows,indent=2))
    response=client.post('/v1/workbench/sessions/'+sid+'/reference-layout/prepare',
        headers={'Idempotency-Key':f'dev21-scoped-pdf-{case["case"]}'},
        json={'target_version':s['version'],'template_id':s['structure']['template_id']})
    r.update(http_status=response.status_code,status='ADMITTED' if response.is_success else 'REJECTED')
    if not response.is_success:r['detail']=response.json().get('detail')
    path.write_text(json.dumps(rows,indent=2));print(r,flush=True)
