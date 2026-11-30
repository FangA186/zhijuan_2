"""Rebuild a frozen saved student job locally; do not mutate its database record."""
import os
os.environ["ZHIJUAN_SOFFICE_PATH"]="/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies/bin/override/soffice"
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
session=WorkbenchRepository(repo).get('2caa7e20-2390-566b-a36f-91e718a6bc4e')
job=repo.get_by_job_id(session['state']['workflow']['generation_job_id'])
rows=repo.results(job['job_id'])
try:
 context,source=native_render_context(session,job,rows)
 docx,pdf,report=_student_docx(job,rows,context,session['state']['structure'],source)
 (out/'math8-student.docx').write_bytes(docx)
 (out/'math8-student.pdf').write_bytes(pdf)
 (out/'math8-render-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 print('FILES_READY',report['status'])
except Exception as error:
 traceback.print_exc()
 if getattr(error,"candidate_docx",None):(out/"math8-failed-candidate.docx").write_bytes(error.candidate_docx)
 if hasattr(error,'report'):
  (out/'math8-render-failure.json').write_text(json.dumps(error.report,ensure_ascii=False,indent=2))
