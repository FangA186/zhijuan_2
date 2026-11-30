"""Read saved PDF layouts, plans, and original pages for independent repair."""
import json
from pathlib import Path
import pypdfium2 as pdfium
from services.api.settings import settings
from services.workbench.repository import WorkbenchRepository
from services.api.repositories import PostgresJobRepository
from services.template_search.storage import TemplateFileStore
out=Path(__file__).parent
for name,sid in [('yunnan','4b2e0aa7-7229-5295-8274-9a63b08f084a'),('civics','44333bf6-5baa-594d-a8c8-5085b6c2edc7')]:
 s=WorkbenchRepository().get(sid);st=s['state'];r=st['reference_layout'];j=PostgresJobRepository().get_by_job_id(st['workflow']['plan_job_id']) if st['workflow'].get('plan_job_id') else None
 (out/f'{name}-repair-state.json').write_text(json.dumps(s,ensure_ascii=False,indent=2))
 print(name,s['version'],'layout',r['version'],len(r['layout']['pages']),'workflow',st['workflow'].get('stage'),'keys',list(st['workflow']))
 print('structure',[(x['id'],x['title'],len(x['questions'])) for x in st['structure']['sections']]);print('layout sample',str(r['layout']['pages'][0])[:1200])
 for f in s['files']:
  if f['kind']=='original' and f['media_type']=='application/pdf':
   from services.template_documents.repository import TemplateDocumentRepository
   bundle=TemplateDocumentRepository().get_source_bundle(f['template_id']);asset=next(a for a in bundle['assets'] if a['asset_id']==f['id']);data=TemplateFileStore().read(asset['storage_key']);(out/f'{name}-original.pdf').write_bytes(data)
   folder=out/f'{name}-original-pages';folder.mkdir(exist_ok=True)
   with pdfium.PdfDocument(data) as d:
    for n,p in enumerate(d,1):p.render(scale=1.25).to_pil().save(folder/f'{n}.png')
