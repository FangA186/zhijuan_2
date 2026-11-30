"""Read-only reproduction of native source probe differences."""
import difflib
import json
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.reference_layout.native_baseline import student_source_package
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_source_flow_probe import make_flow_probe
from services.template_documents.source_conversion import docx_to_pdf
import pypdfium2 as pdfium
from PIL import ImageChops
out=Path(__file__).parent
repo=PostgresJobRepository()
session=WorkbenchRepository(repo).get('0a541003-528a-5507-ac83-2b9c2d27ffdc')
job=repo.get_by_job_id(session['state']['workflow']['generation_job_id'])
context,source=native_render_context(session,job,repo.results(job['job_id']))
manifest=context['native_template']['manifest']
excluded={e['paragraph_id'] for e in manifest['entries'] if e['action']=='exclude'}
ids=[p for p in source_tree(source)[1] if p not in excluded]
source=student_source_package(source,manifest)
probe,allowed=make_flow_probe(source,ids)
(out/'math9-source.docx').write_bytes(source)
(out/'math9-probe.docx').write_bytes(probe)
a,b=docx_to_pdf(source),docx_to_pdf(probe)
(out/'math9-source.pdf').write_bytes(a)
(out/'math9-probe.pdf').write_bytes(b)
rows=[]
with pdfium.PdfDocument(a) as left,pdfium.PdfDocument(b) as right:
 for i in range(len(left)):
  x=left[i].get_textpage().get_text_range();y=right[i].get_textpage().get_text_range()
  diff=list(difflib.unified_diff(x.splitlines(),y.splitlines()))
  box=ImageChops.difference(left[i].render(scale=1).to_pil().convert('RGB'),right[i].render(scale=1).to_pil().convert('RGB')).getbbox()
  rows.append({'page':i+1,'text_diff':diff,'ink_bbox':box})
(out/'math9-probe-diff.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2))
print(json.dumps(rows,ensure_ascii=False))
