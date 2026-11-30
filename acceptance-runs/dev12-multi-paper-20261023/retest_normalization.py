"""One post-deployment trial per case affected by declared-group normalization."""
import base64
import json
import runpy
from pathlib import Path
OUT=Path(__file__).resolve().parent
context=runpy.run_path(str(OUT/'run_matrix.py'))  # Existing ledger prevents original admissions.
client=context['client'];cases=context['cases']
ledger=OUT/'normalization-trials.json'
rows=json.loads(ledger.read_text()) if ledger.exists() else []
for index in (0,4,5):
    if any(r['case']==index for r in rows):continue
    case=cases[index];key=f'reliability-20261023-group-normalization-{index}-v1'
    res=client.post('/v1/workbench/sessions',headers={'Idempotency-Key':key})
    res.raise_for_status();state=res.json()
    row={'case':index,'name':case['name'],'session_id':state['session_id'],'status':'ADMISSION_STARTED'}
    rows.append(row);ledger.write_text(json.dumps(rows,ensure_ascii=False,indent=2))
    res=client.post('/v1/workbench/sessions/'+row['session_id']+'/uploads',
        headers={'Idempotency-Key':key+'-upload'},json={'target_version':state['version'],
        'files':[{'filename':n,'content_base64':base64.b64encode(data).decode()} for n,data in case['files']],
        'structure_upload_indexes':case['primary'],'text':case['text']})
    row.update(http_status=res.status_code,status='ADMITTED' if res.is_success else 'ADMISSION_FAILED')
    ledger.write_text(json.dumps(rows,ensure_ascii=False,indent=2));print(index,row['status'],flush=True)
