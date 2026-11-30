"""Bind real browser downloads to current database versions and render Word."""
import hashlib,json,os,sys
from pathlib import Path
from services.api.settings import settings
from services.workbench.repository import WorkbenchRepository
from services.template_search.storage import TemplateFileStore
from services.template_documents.source_conversion import docx_to_pdf
import pypdfium2 as pdfium
out=Path(__file__).parent
name=sys.argv[1]
sid={'geo':'3b086e6a-517f-5f57-b2c1-39454ba2e1bf','math9':'0a541003-528a-5507-ac83-2b9c2d27ffdc','chinese':'f3f83dce-915c-50e5-962d-b1e67967f48b','math8':'2caa7e20-2390-566b-a36f-91e718a6bc4e'}[name]
s=WorkbenchRepository().get(sid);report=s['state']['workflow']['render_fit_report']
assert s['state']['workflow']['stage']=='completed'
paths=json.loads((out/f'{name}-font-downloads.json').read_text());rows=[]
for f in s['files']:
 if f['kind']!='generated':continue
 raw=TemplateFileStore().read(f['storage_key']);sha=hashlib.sha256(raw).hexdigest()
 row={'id':f['id'],'status':f['status'],'sha256':sha}
 if f['status']=='READY':
  ext='pdf' if f['media_type']=='application/pdf' else 'docx'
  assert sha==f['content_sha256']==report['student_'+ext+'_sha256']
  path=next(p for p in paths if p.endswith('.'+ext));assert raw==Path(path).read_bytes()
  (out/f'{name}-current.{ext}').write_bytes(raw);row['browser_current_matches']=True
 rows.append(row)
(out/f'{name}-live-files.json').write_text(json.dumps(rows,indent=2))
(out/f'{name}-live-render-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
os.environ['ZHIJUAN_SOFFICE_PATH']='/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice'
word=docx_to_pdf((out/f'{name}-current.docx').read_bytes())
(out/f'{name}-word-roundtrip.pdf').write_bytes(word)
folder=out/f'{name}-font-live-pages';folder.mkdir(exist_ok=True)
pixels={}
for kind,data in [('pdf',(out/f'{name}-current.pdf').read_bytes()),('word',word)]:
 with pdfium.PdfDocument(data) as doc:
  pixels[kind]=[]
  for n,page in enumerate(doc,1):
   im=page.render(scale=1.5).to_pil();im.save(folder/f'{kind}-{n}.png')
   pixels[kind].append(hashlib.sha256(im.tobytes()).hexdigest())
assert pixels['pdf']==pixels['word']
(out/f'{name}-font-page-equivalence.json').write_text(json.dumps({'session_version':s['version'],'pixel_identical':True,'pages':len(pixels['pdf']),'hashes':pixels},indent=2))
print(name,s['version'],len(pixels['pdf']),'Word/PDF identical; actual downloads match')
