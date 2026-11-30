"""Pure local complete-paper rendering from immutable current student candidates."""
from pathlib import Path
import json
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.native_template_workflow import native_render_context
from services.workbench.native_generated import render_native_generated
from services.reference_layout.native_baseline import student_source_package
from services.reference_layout.native_source_flow import preserve_question_flow,SourceFlowError
from services.reference_layout.native_manifest import source_tree
from services.template_documents.source_conversion import docx_to_pdf
r=PostgresJobRepository();job=r.get_by_job_id('83f88d68-6d52-4852-a499-4bf6285f7bd7');session=WorkbenchRepository(r).get(job['workbench_session_id']);rows=r.results(job['job_id']);layout,source=native_render_context(session,job,rows)
out=Path(__file__).resolve().parent
base=(out/'source-flow-fresh-base.docx').read_bytes();pdf=(out/'source-flow-fresh-base.pdf').read_bytes();report={}
(out/'source-flow-fresh-base.docx').write_bytes(base);(out/'source-flow-fresh-base.pdf').write_bytes(pdf)
manifest=session['state']['native_template']['manifest'];_,original=source_tree(source);excluded={e['paragraph_id'] for e in manifest['entries'] if e['action']=='exclude'};ids=[p for p in original if p not in excluded]
try:
 result,flow=preserve_question_flow(student_source_package(source,manifest),base,manifest,ids,docx_to_pdf)
 (out/'source-flow-trial.docx').write_bytes(result);(out/'source-flow-trial.pdf').write_bytes(docx_to_pdf(result))
except SourceFlowError as exc:
 flow=exc.report
 if exc.candidate_docx:
  (out/'source-flow-rejected.docx').write_bytes(exc.candidate_docx);(out/'source-flow-rejected.pdf').write_bytes(docx_to_pdf(exc.candidate_docx))
(out/'source-flow-trial-report.json').write_text(json.dumps(flow,ensure_ascii=False,indent=2))
print(json.dumps({'status':flow['status'],'region_count':len(flow['regions']),'failures':flow['failures'],'body_padding':[(v['owner'],v['blank_lines']) for v in flow['regions'] if v['blank_lines']]},ensure_ascii=False))
