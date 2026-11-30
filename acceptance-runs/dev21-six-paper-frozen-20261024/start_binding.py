"""Explicit native binding trials only after independently saved structures."""
import json
from pathlib import Path
import httpx
OUT=Path(__file__).resolve().parent
client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False,timeout=60)
path=OUT/'binding-trials.json'
records=json.loads(path.read_text()) if path.exists() else []
for case in json.loads((OUT/'scoped-matrix.json').read_text()):
    if case['case'] != int(__import__('sys').argv[1]):continue
    if any(row['case']==case['case'] for row in records):continue
    sid=case['session_id'];snapshot=client.get('/v1/workbench/sessions/'+sid).json()
    if not snapshot.get('structure') or not (snapshot.get('native_binding') or {}).get('eligible'):
        print(case['case'],'not eligible',flush=True);continue
    row={'case':case['case'],'session_id':sid,'status':'ADMISSION_STARTED',
         'structure_before':snapshot['structure']}
    records.append(row);path.write_text(json.dumps(records,ensure_ascii=False,indent=2))
    response=client.post('/v1/workbench/sessions/'+sid+'/native-binding',
        headers={'If-Match':str(snapshot['version']),'Idempotency-Key':f'dev21-scoped-native-{case["case"]}-v1'},
        json={'authorize_model':True})
    row.update(http_status=response.status_code,status='ADMITTED' if response.is_success else 'REJECTED')
    if response.is_success:row['job_id']=(response.json().get('task') or {}).get('id')
    else:row['detail']=response.json().get('detail')
    path.write_text(json.dumps(records,ensure_ascii=False,indent=2));print(case['case'],row['status'],flush=True)
