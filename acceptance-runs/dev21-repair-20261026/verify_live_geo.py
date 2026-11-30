"""Verify current registered bytes and retained earlier files after real UI rebuild."""
import json,hashlib
from pathlib import Path
from services.api.settings import settings
from services.workbench.repository import WorkbenchRepository
from services.template_search.storage import TemplateFileStore
out=Path(__file__).parent;r=WorkbenchRepository();s=r.get('3b086e6a-517f-5f57-b2c1-39454ba2e1bf');store=TemplateFileStore();report=s['state']['workflow']['render_fit_report'];rows=[]
for f in s['files']:
 if f['kind']!='generated':continue
 raw=store.read(f['storage_key']);ext='pdf' if f['media_type']=='application/pdf' else 'docx';sha=hashlib.sha256(raw).hexdigest()
 rows.append({'id':f['id'],'status':f['status'],'sha256':sha,'content_matches':sha==f.get('content_sha256') if f.get('content_sha256') else None,'current_report_matches':sha==report.get('student_'+ext+'_sha256')})
 if f['status']=='READY':(out/('geo-current.'+ext)).write_bytes(raw)
(out/'geo-live-files.json').write_text(json.dumps(rows,indent=2));print(rows)
