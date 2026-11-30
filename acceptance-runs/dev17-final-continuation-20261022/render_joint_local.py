"""No-model local rendering only, with all production guards and latest public candidates."""
from pathlib import Path
import json
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.workbench.native_generated import render_native_generated
r=PostgresJobRepository();job=r.get_by_job_id('83f88d68-6d52-4852-a499-4bf6285f7bd7')
s=WorkbenchRepository(r).get(job['workbench_session_id']);rows=r.results(job['job_id']);layout,source=native_render_context(s,job,rows)
out=Path(__file__).resolve().parent
try:
 docx,pdf,report=render_native_generated(job,rows,layout,s['state']['structure'],source)
 (out/'joint-student.docx').write_bytes(docx);(out/'joint-student.pdf').write_bytes(pdf)
except Exception as exc:
 report=getattr(exc,'report',None) or getattr(exc,'fit_report',None) or {'error_type':type(exc).__name__,'error_code':str(exc)}
(out/'joint-render-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
print(json.dumps({'status':report.get('status'),'page_count':report.get('page_count'),'mechanical':report.get('mechanical_pdf_validation',{}).get('status'),'errors':report.get('issues') or report.get('failures') or report.get('error_code')},ensure_ascii=False))
