"""Explicit fresh trials for two terminal failures, retaining first-attempt evidence."""
import base64
import json
from pathlib import Path
import httpx
OUT=Path(__file__).resolve().parent
original=json.loads((OUT/'matrix.json').read_text())
client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False,timeout=180)
ledger=OUT/'retests.json'
rows=json.loads(ledger.read_text()) if ledger.exists() else []
for index in (0,1):
    if any(r['case']==index for r in rows):continue
    old=original[index]
    state=client.get('/v1/workbench/sessions/'+old['session_id']).json()
    assert state['task']['status']=='FAILED'
    key=f'reliability-20261023-case-{index}-retest1'
    response=client.post('/v1/workbench/sessions',headers={'Idempotency-Key':key})
    response.raise_for_status();session=response.json()
    row={'case':index,'session_id':session['session_id'],'original_session_id':old['session_id'],
         'name':old['name'],'status':'ADMISSION_STARTED'}
    rows.append(row);ledger.write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    path=OUT.parents[1]/old['files'][0]['name']
    response=client.post('/v1/workbench/sessions/'+row['session_id']+'/uploads',
        headers={'Idempotency-Key':key+'-upload'},json={'target_version':session['version'],
        'files':[{'filename':path.name,'content_base64':base64.b64encode(path.read_bytes()).decode()}],
        'structure_upload_indexes':[0],'text':'请提取这份参考试卷的结构与原版式，先供我核对。仅学生卷。'})
    row.update(http_status=response.status_code,status='ADMITTED' if response.is_success else 'ADMISSION_FAILED')
    ledger.write_text(json.dumps(rows,ensure_ascii=False,indent=2));print(index,row['status'],flush=True)
