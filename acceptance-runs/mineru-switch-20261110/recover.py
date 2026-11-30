"""Reuse only the authorized test session's authenticated, completed response."""
import json
from pathlib import Path
from types import SimpleNamespace
from tools.local_runtime import load_dotenv
load_dotenv()
from services.template_documents.repository import TemplateDocumentRepository
from services.template_documents.jobs import ParseJobRepository
from services.workbench.structure_runtime import TemplateStructureRuntime
from services.agent_runtime.dsh.session_log import read_terminal,task_log_path
from services.agent_runtime.validation.final_payload import decode_final_payload
from services.workbench.mineru_outline import layout_outline,save_layout_outline

admission=json.loads(Path(__file__).with_name('admission.json').read_text())
jobs=ParseJobRepository()
job=jobs.get(admission['job'])
assert job['workbench_session_id']==admission['sid'] and job['status']=='FAILED'
bundle=TemplateDocumentRepository(jobs.jobs).get_source_bundle(job['template_id'])
req=TemplateStructureRuntime(adapter=object())._request(job,bundle)
terminal=read_terminal(task_log_path('.runtime/dsh-runs',req.task_ref),req.task_ref)
assert terminal['completed'] and terminal['status']=='completed' and not terminal['partial']
assert any(u['task_ref']==req.task_ref and u['total_tokens']==terminal['usage']['total_tokens'] for u in job['usage_runs'])
payload,err=decode_final_payload(req,terminal)
assert err==job['error_code']
outline=layout_outline(job,bundle,SimpleNamespace(status='FAILED',error_code=err,payload=payload))
assert outline
save_layout_outline(jobs,job,outline,recovering=True)
print('Saved verified headings:',len(outline['headings']),'question structure validated: false, additional model calls: 0')
