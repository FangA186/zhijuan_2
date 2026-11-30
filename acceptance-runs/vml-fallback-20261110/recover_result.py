"""Validate the previously paid terminal result and save using the ordinary worker path."""
import json
from pathlib import Path

from tools.local_runtime import load_dotenv
load_dotenv()
from services.agent_runtime.dsh.session_log import read_terminal, task_log_path
from services.agent_runtime.validation.final_payload import decode_final_payload
from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.structure_feedback import StructureFeedback
from services.workbench.structure_runtime import TemplateStructureRuntime
from services.workbench.structure_worker import _save, _update

jobs = ParseJobRepository()
job = jobs.get('dd8a5e5f-77fe-498c-b337-289b2c6dbea8')
sid = '6770cf87-6f61-524b-94a3-393a3f6c0f76'
assert job['workbench_session_id'] == sid and not job.get('superseded_by') and not job.get('stop_requested')
assert job['status'] == 'FAILED' and job['error_code'] == 'HERMES_OUTPUT_INVALID:wire:required:root'
templates = TemplateDocumentRepository(jobs.jobs)
assert templates.get_source_revision(job['template_id']) == job['source_revision']
row = WorkbenchRepository(jobs.jobs).get(sid)
assert row['state']['task']['id'] == job['job_id'] and row['state']['task']['status'] == 'FAILED'
assert row['version'] == job['workbench_session_version'] + 1
bundle = templates.get_source_bundle(job['template_id'])
assert bundle['complete'] and not bundle['errors']
req = TemplateStructureRuntime(adapter=object())._request(job, bundle)
terminal = read_terminal(task_log_path('.runtime/dsh-runs', req.task_ref), req.task_ref)
assert terminal['completed'] and not terminal['partial'] and terminal['status'] == 'completed'
assert any(u['task_ref'] == req.task_ref and u['total_tokens'] == terminal['usage']['total_tokens']
           for u in job['usage_runs'])
value, error = decode_final_payload(req, terminal)
assert error is None and value['native_binding_proposal'] is None
assert value['template_id'] == job['template_id']
# fail_task advances the session version once. save_structure still performs
# the optimistic session-version check inside its write transaction.
feedback = StructureFeedback.resume(job, lambda changes: _update(jobs, job['job_id'], **changes))
saved = _save({**job, 'workbench_session_version':row['version']}, jobs, bundle, value, feedback)
assert saved['status'] == 'COMPLETED'
feedback.stage('done')
print(json.dumps({'status':saved['status'], 'sections':len(value['sections']),
                  'received_questions':[len(s['questions']) for s in value['sections']],
                  'native_binding':saved['binding_stage']['status'], 'additional_provider_calls':0}))
