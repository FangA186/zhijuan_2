"""Authorized fresh-session upload matrix; never retries an admitted request."""
import base64
import hashlib
import json
from pathlib import Path
import httpx
from services.api.settings import settings
from services.template_documents.repository import TemplateDocumentRepository
from services.template_search.storage import TemplateFileStore

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[1]
files = [ROOT / name for name in (
    '地理期中模拟卷.docx',
    '副本2026秋九年级数学期末试题卷_第26题已替换_排版修复版.docx',
    '副本一年级语文1至3单元_课堂练习_修改版_A3可编辑.docx',
    '齐齐哈尔_八年级数学期中模拟卷_题图标注留白高清终版.docx')]
files.append(Path('/Users/fangzengxing/Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files/wxid_4e4cxl3o2r5322_e311/temp/RWTemp/2026-10/e307b4c3c96179435f1b68208a4673a5/2026年云南初中学业水平考试试卷.pdf'))
cases = [{'name': p.stem, 'files': [(p.name, p.read_bytes())], 'primary': [0],
          'text': '请提取这份参考试卷的结构与原版式，先供我核对。仅学生卷。'} for p in files]
snapshot = TemplateDocumentRepository().get_source_snapshot('af52199f-2e8f-4279-bb50-28da8e6e1c32')
refs = snapshot['file_refs']
cases.append({'name': '道法PDF及两张补充图',
    'files': [(a['filename'], TemplateFileStore().read(a['storage_key'])) for a in refs],
    'primary': [i for i, a in enumerate(refs) if a['source_purpose'] == 'template'],
    'text': '参考卷是25七年级道德与法治期中试卷.pdf，其他两张图片是补充资料。帮我出一份七年级上册道德与法治的期末试卷，仅学生卷。'})
client = httpx.Client(base_url='http://127.0.0.1:8000', trust_env=False, timeout=180)
ledger = OUT / 'matrix.json'
results = json.loads(ledger.read_text()) if ledger.exists() else []
for index, case in enumerate(cases):
    if any(r['case'] == index for r in results): continue
    key = f'reliability-20261023-physical-pages-case-{index}-v1'
    session = client.post('/v1/workbench/sessions', headers={'Idempotency-Key': key})
    session.raise_for_status(); state = session.json()
    record = {'case': index, 'name': case['name'], 'session_id': state['session_id'],
        'files': [{'name': n, 'sha256': hashlib.sha256(data).hexdigest(), 'bytes': len(data)}
                  for n, data in case['files']], 'status': 'ADMISSION_STARTED'}
    results.append(record); ledger.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    response = client.post(f"/v1/workbench/sessions/{state['session_id']}/uploads",
        headers={'Idempotency-Key': key + '-upload'}, json={'target_version': state['version'],
        'files': [{'filename': n, 'content_base64': base64.b64encode(data).decode()} for n, data in case['files']],
        'structure_upload_indexes': case['primary'], 'text': case['text']})
    record['http_status'] = response.status_code
    if response.is_success:
        record['status'] = 'ADMITTED'
    else:
        record['status'] = 'ADMISSION_FAILED'
        record['detail'] = response.json().get('detail')
    ledger.write_text(json.dumps(results, ensure_ascii=False, indent=2))
    print(index, case['name'], record['status'], flush=True)
