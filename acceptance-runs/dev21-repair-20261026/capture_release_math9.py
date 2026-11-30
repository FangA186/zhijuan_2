"""Capture the actual currently registered files after browser download verification."""
import json,hashlib,os
from pathlib import Path
from services.api.settings import settings
from services.workbench.repository import WorkbenchRepository
from services.template_search.storage import TemplateFileStore
from services.template_documents.source_conversion import docx_to_pdf
out=Path(__file__).parent;sid='0a541003-528a-5507-ac83-2b9c2d27ffdc';s=WorkbenchRepository().get(sid);report=s['state']['workflow']['render_fit_report'];paths=json.loads((out/'math9-release-downloads.json').read_text());rows=[]
assert s['state']['workflow']['stage']=='completed'
for f in s['files']:
 if f['kind']!='generated':continue
 raw=TemplateFileStore().read(f['storage_key']);sha=hashlib.sha256(raw).hexdigest();row={'id':f['id'],'status':f['status'],'sha256':sha}
 if f['status']=='READY':
  ext='pdf' if f['media_type']=='application/pdf' else 'docx';assert sha==f['content_sha256']==report['student_'+ext+'_sha256']
  assert raw==Path(paths['releaseMathPdf' if ext=='pdf' else 'releaseMathWord']).read_bytes()
  (out/f'math9-current.{ext}').write_bytes(raw);row['browser_current_matches']=True
 rows.append(row)
(out/'math9-live-files.json').write_text(json.dumps(rows,indent=2));(out/'math9-live-render-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
os.environ['ZHIJUAN_SOFFICE_PATH']='/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice'
(out/'math9-word-roundtrip.pdf').write_bytes(docx_to_pdf((out/'math9-current.docx').read_bytes()))
print('Current browser bytes and source-window report verified',s['version'])
