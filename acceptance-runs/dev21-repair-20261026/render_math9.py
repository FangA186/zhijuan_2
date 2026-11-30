"""Rebuild a frozen saved student job locally; do not mutate its database record."""
import json
import traceback
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.workbench.generated_paper import _student_docx
out=Path(__file__).parent
repo=PostgresJobRepository()
session=WorkbenchRepository(repo).get('0a541003-528a-5507-ac83-2b9c2d27ffdc')
job=repo.get_by_job_id(session['state']['workflow']['generation_job_id'])
rows=repo.results(job['job_id'])
try:
 context,source=native_render_context(session,job,rows)
 docx,pdf,report=_student_docx(job,rows,context,session['state']['structure'],source)
 (out/'math9-student.docx').write_bytes(docx)
 (out/'math9-student.pdf').write_bytes(pdf)
 (out/'math9-render-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 print('FILES_READY',report['status'])
except Exception as error:
 traceback.print_exc()
 if hasattr(error,'report') or hasattr(error,'fit_report'):
  (out/'math9-render-failure.json').write_text(json.dumps(getattr(error,'report',getattr(error,'fit_report',None)),ensure_ascii=False,indent=2))
