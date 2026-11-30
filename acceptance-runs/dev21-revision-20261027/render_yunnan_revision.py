"""Read-only local render of the revised job; saves candidate files and the fit report."""
import json, traceback
from pathlib import Path
from tools.local_runtime_config import load_dotenv
load_dotenv()
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.pdf_component_workflow import render_pdf_generated
from services.workbench.reference_layout_errors import LayoutRenderError
HERE=Path(__file__).parent
sid='4b2e0aa7-7229-5295-8274-9a63b08f084a'
repo=PostgresJobRepository(); session=WorkbenchRepository(repo).get(sid)
job=repo.get_by_job_id(session['state']['workflow']['generation_job_id'])
rows=repo.results(job['job_id'])
layout={'pdf_component_template':session['state']['pdf_component_template']}
try:
    docx,pdf,report=render_pdf_generated(job,rows,layout,session['state']['structure'])
    (HERE/'render'/'candidate.docx').write_bytes(docx); (HERE/'render'/'candidate.pdf').write_bytes(pdf)
    (HERE/'render'/'report.json').write_text(json.dumps(report,ensure_ascii=False,indent=1))
    print('PASS pages',report['page_count'])
except LayoutRenderError as exc:
    docx=getattr(exc,'candidate_docx',None); pdf=getattr(exc,'candidate_pdf',None)
    if docx: (HERE/'render'/'candidate.docx').write_bytes(docx)
    if pdf: (HERE/'render'/'candidate.pdf').write_bytes(pdf)
    (HERE/'render'/'report.json').write_text(json.dumps(exc.fit_report,ensure_ascii=False,indent=1))
    print('FAIL issues',len((exc.fit_report or {}).get('issues',[])))
    for issue in (exc.fit_report or {}).get('issues',[])[:20]: print(issue)
