"""Early fit check: current saved questions plus explicit placeholders, never delivery."""
import json,runpy
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.pdf_component_renderer import render_pdf_components
r=Path(__file__).parent
# Build placeholder skeletons only; reuse their existing source contracts.
code=(r/'render_yunnan_frame_rehearsal.py').read_text().split('try:\n')[0];scope={'__file__':str(r/'render_yunnan_frame_rehearsal.py')};exec(compile(code,'private-placeholder-skeleton','exec'),scope)
repo=PostgresJobRepository();job=repo.get_by_job_id('366c2bec-f7cc-4d89-92f7-93bad7fb53a3');saved={x['slot_id']:x['candidate']['public'] for x in repo.results(job['job_id'])}
questions=[saved.get(s['slot_id'],q) for s,q in zip(scope['plan']['slots'],scope['questions'],strict=True)]
manifest=json.loads((r/'yunnan-reviewed-furniture-manifest.json').read_text());backgrounds={m['page']:{'png':(r/'yunnan-reviewed-furniture'/f"{m['page']}.png").read_bytes(),'sha256':m['retained_sha256']} for m in manifest}
try:
 docx,pdf,report=render_pdf_components(scope['binding'],questions,scope['plan']['canonical_spec'],scope['structure'],reviewed_backgrounds=backgrounds)
 report.update(scope='PARTIAL_QUESTIONS_PLUS_PLACEHOLDERS_NOT_DELIVERABLE',saved_groups=len(saved));(r/'yunnan-partial-fit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('CURRENT_SAVED_FIT',len(saved))
except Exception as e:
 report=getattr(e,'fit_report',{'exception':type(e).__name__,'code':str(e)});report.update(scope='PARTIAL_QUESTIONS_PLUS_PLACEHOLDERS_NOT_DELIVERABLE',saved_groups=len(saved));(r/'yunnan-partial-fit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 if getattr(e,'candidate_pdf',None):(r/'yunnan-partial-failed.pdf').write_bytes(e.candidate_pdf)
 print('FIT_REPAIR_REQUIRED',len(saved),len(report.get('issues',[])),report.get('code'))
