"""Frozen-build six-paper trials using verified original uploads, never old generated outputs."""
import base64
import hashlib
import json
import sys
from pathlib import Path
import httpx
from services.api.settings import settings
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.template_search.storage import TemplateFileStore
OUT=Path(__file__).resolve().parent
source_rows=json.loads((OUT.parent/'dev12-schema-stages-20261024/matrix.json').read_text())
ledger=OUT/'scoped-matrix.json';records=json.loads(ledger.read_text()) if ledger.exists() else []
selected={int(value) for value in sys.argv[1:]} if len(sys.argv)>1 else set(range(6))
client=httpx.Client(base_url='http://127.0.0.1:8000',trust_env=False,timeout=120)
assert client.get('/readyz').status_code==200
for case in source_rows:
    index=case['case']
    if index not in selected or any(row['case']==index for row in records):continue
    previous=WorkbenchRepository().get(case['session_id'])
    original=next(f for f in previous['files'] if f['kind']=='original')
    snapshot=TemplateDocumentRepository().get_source_snapshot(original['template_id'])
    files=snapshot['file_refs'];expected={f['name']:f['sha256'] for f in case['files']}
    uploads=[]
    for ref in files:
        data=TemplateFileStore().read(ref['storage_key'])
        assert hashlib.sha256(data).hexdigest()==expected[ref['filename']]
        uploads.append({'filename':ref['filename'],'content_base64':base64.b64encode(data).decode()})
    key=f'dev21-frozen-schema-20261024-{index}-v2'
    response=client.post('/v1/workbench/sessions',headers={'Idempotency-Key':key})
    response.raise_for_status();session=response.json()
    row={'case':index,'name':case['name'],'session_id':session['session_id'],
         'source_session_id':case['session_id'],'original_files':case['files'],'status':'ADMISSION_STARTED'}
    records.append(row);ledger.write_text(json.dumps(records,ensure_ascii=False,indent=2))
    text=('参考卷是25七年级道德与法治期中试卷.pdf，其他两张图片是补充资料。帮我出一份七年级上册道德与法治期末试卷，原版式，仅学生卷。'
          if index==5 else '请按参考卷保持原版式，先提取结构，再逐步确认要求并生成新的学生卷。本次只生成学生卷。')
    response=client.post('/v1/workbench/sessions/'+session['session_id']+'/uploads',
        headers={'Idempotency-Key':key+'-upload'},json={'target_version':session['version'],'files':uploads,
        'structure_upload_indexes':[i for i,f in enumerate(files) if f.get('source_purpose','template')=='template'],'text':text})
    row.update(http_status=response.status_code,status='ADMITTED' if response.is_success else 'REJECTED')
    if not response.is_success:row['detail']=response.json().get('detail')
    ledger.write_text(json.dumps(records,ensure_ascii=False,indent=2));print(index,row['status'],flush=True)
