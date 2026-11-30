"""Capture pre-validation render inputs for diagnosis; never register artifacts."""
from pathlib import Path
from unittest.mock import patch
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.workbench.generated_paper import _student_docx
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_model import NS,text
r=PostgresJobRepository();s=WorkbenchRepository(r).get('0a541003-528a-5507-ac83-2b9c2d27ffdc');j=r.get_by_job_id(s['state']['workflow']['generation_job_id']);rows=r.results(j['job_id']);ctx,src=native_render_context(s,j,rows)
def capture(source,candidate,manifest,**kw):
 Path(__file__).with_name('math9-unvalidated.docx').write_bytes(candidate)
 a=package(source)[1].findall('.//w:p',NS);b=package(candidate)[1].findall('.//w:p',NS)
 for i in [3,30,34,46,49,59,61,79]:print(i,repr(text(a[i-1])),repr(text(b[i-1])))
 raise RuntimeError('DIAGNOSTIC_CAPTURE_ONLY')
try:
 with patch('services.reference_layout.native_lineboxes.preserve_source_lineboxes',side_effect=capture):
  _student_docx(j,rows,ctx,s['state']['structure'],src)
except RuntimeError as e:
 if str(e)!='DIAGNOSTIC_CAPTURE_ONLY':raise
