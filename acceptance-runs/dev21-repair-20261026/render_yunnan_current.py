"""Render saved questions locally with strict current PDF source identity."""
import json,traceback
from pathlib import Path
from services.api.settings import settings
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.student_workflow import render_context
from services.workbench.generated_paper import render_generated_artifacts
r=Path(__file__).parent;repo=PostgresJobRepository();s=WorkbenchRepository(repo).get('4b2e0aa7-7229-5295-8274-9a63b08f084a');j=repo.get_by_job_id(s['state']['workflow']['generation_job_id']);rows=repo.results(j['job_id'])
try:
 layout,source=render_context(s,j,rows,j['spec_snapshot']['confirmed_template']);files,report=render_generated_artifacts(j,rows,layout,s['state']['structure'],source)
 for _,name,_,data in files:(r/('yunnan-current-'+name)).write_bytes(data)
 (r/'yunnan-current-render.json').write_text(json.dumps(report,ensure_ascii=False,indent=2));print('FILES_READY',report['page_count'])
except Exception as e:
 traceback.print_exc();report=getattr(e,'fit_report',{'code':str(e),'exception':type(e).__name__});(r/'yunnan-current-render-failure.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
 if getattr(e,'candidate_pdf',None):(r/'yunnan-current-failed.pdf').write_bytes(e.candidate_pdf)
