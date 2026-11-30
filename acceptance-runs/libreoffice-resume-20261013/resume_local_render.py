"""Recover this converter-failed job from its existing completed Hermes result only."""
import json
from pathlib import Path
from services.api.settings import settings
from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.repository import WorkbenchRepository
from services.workbench.structure_runtime import TemplateStructureRuntime
from services.workbench.structure_worker import _save

JOB_ID = '25512cf2-3175-43c2-938f-1656a3d01b0e'
SESSION_ID = 'bc1153eb-9fb8-5cdd-aad7-cf849c598478'
OUT = Path('acceptance-runs/libreoffice-resume-20261013/recovery.json')
jobs = ParseJobRepository()
job = jobs.get(JOB_ID)
repo = WorkbenchRepository(jobs.jobs)
session = repo.get(SESSION_ID)
assert job['status'] == 'FAILED' and job['error'] == 'DOCX预览需要配置LibreOffice转换器'
assert job['workbench_session_id'] == SESSION_ID
assert session['version'] == job['workbench_session_version'] + 1 == 3
assert session['state']['task']['id'] == JOB_ID and not session['state'].get('structure')
assert all(f['kind'] == 'original' for f in session['files'])
bundle = TemplateDocumentRepository(jobs.jobs).get_source_bundle(job['template_id'])
assert bundle and bundle.get('complete') and not bundle.get('errors')
agent = TemplateStructureRuntime()
transport = agent.adapter._template_parser_transport
request = transport._request
methods = []
def read_only(method, path, *args, **kwargs):
    assert method == 'GET' and path == '/v1/runs/' + job['hermes_run_id']
    methods.append(method)
    return request(method, path, *args, **kwargs)
transport._request = read_only
result = agent.reconcile(job, bundle, job['hermes_run_id'])
report = {'job_id': JOB_ID, 'session_id': SESSION_ID, 'hermes_methods': methods,
          'result_status': result.status, 'new_model_calls': 0}
if result.status != 'SUCCEEDED' or result.payload is None:
    report['error_code'] = result.error_code
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit('Existing result unavailable; no recovery or new call attempted')
try:
    # The sole intervening session version is the recorded failure above.
    recovery_job = {**job, 'workbench_session_version': session['version']}
    saved = _save(recovery_job, jobs, bundle, result.payload)
    after = repo.get(SESSION_ID)
    report.update(status=saved['status'], session_version=after['version'],
                  blank_files=[{'name': f['name'], 'id': f['id']} for f in after['files'] if f['kind'] == 'blank'])
except Exception as exc:
    report.update(status='FAILED', error_type=type(exc).__name__, error=str(exc))
finally:
    OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2))
print(json.dumps(report, ensure_ascii=False))
