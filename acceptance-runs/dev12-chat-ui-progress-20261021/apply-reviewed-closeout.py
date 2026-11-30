"""One approved incident CAS; expected hashes come only from the reviewed dry run."""
import json
from pathlib import Path

from tools.local_runtime_config import load_dotenv
load_dotenv()
from services.api.repositories import PostgresJobRepository
from services.workbench.repository import WorkbenchRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.workbench.structure_local_closeout import JOB, SESSION, TEMPLATE, digest, SOURCE_SHA
from services.workbench.structure_local_closeout_repository import apply_local_closeout

HERE = Path(__file__).resolve().parent
audit = json.loads((HERE / 'closeout-audit-dryrun.json').read_text())
reviewed = json.loads((HERE / 'closeout-dryrun.json').read_text())
assert reviewed['expected_job_version'] == 7 and reviewed['expected_session_version'] == 2
assert not (HERE / 'closeout-applied.json').exists(), 'Do not execute twice'
repo = PostgresJobRepository()
workbench = WorkbenchRepository(repo)
templates = TemplateDocumentRepository(repo)
job = repo.get_by_job_id(JOB)
session = workbench.get(SESSION)
bundle = templates.get_source_bundle(TEMPLATE)
# Never refresh expected evidence or silently adopt a new version.
assert digest(job) == audit['job_snapshot_sha256'], 'Reviewed job changed'
assert digest(session['state']) == audit['session_state_sha256'], 'Reviewed session changed'
assert digest(bundle) == audit['source_bundle_sha256'], 'Reviewed source changed'
assert job['version'] == 7 and session['version'] == 2

def read_safe():
    with repo.psycopg.connect(repo.dsn) as conn:
        conn.execute('SET TRANSACTION READ ONLY')
        unknown = conn.execute("SELECT snapshot->>'job_id',snapshot FROM generation_jobs "
            "WHERE snapshot->>'status'='RECONCILING' AND snapshot->>'job_id'<>%s", (JOB,)).fetchall()
        outbox = conn.execute('SELECT id,event_type,dispatched_at FROM generation_job_outbox '
                             'WHERE job_id=%s ORDER BY id', (JOB,)).fetchall()
        result_count = conn.execute('SELECT count(*) FROM generation_job_results WHERE job_id=%s',
                                    (JOB,)).fetchone()[0]
        return {str(row[0]): digest(row[1]) for row in unknown}, outbox, result_count

old_unknown, old_outbox, old_results = read_safe()
assert len(old_unknown) == 4
assert len(old_outbox) == 1 and old_outbox[0][0] == 107 and old_results == 0
applied = apply_local_closeout(repo, job, session, bundle, audit)
current = repo.get_by_job_id(JOB)
current_session = workbench.get(SESSION)
current_bundle = templates.get_source_bundle(TEMPLATE)
unknown, outbox, results = read_safe()
source_sha = [a['sha256'] for a in current_bundle['assets'] if a.get('role') == 'original']
report = {'job_id': JOB, 'status': current['status'], 'job_version': current['version'],
    'session_id': SESSION, 'session_version': current_session['version'],
    'session_task_status': current_session['state']['task']['status'],
    'error_code': current['error_code'], 'classification': audit['classification'],
    'usage_status': current['usage_status'],
    'source_sha_unchanged': source_sha == [SOURCE_SHA] and digest(bundle) == digest(current_bundle),
    'source_revision_unchanged': templates.get_source_revision(TEMPLATE) == job['source_revision'],
    'outbox_unchanged': outbox == old_outbox, 'outbox_count': len(outbox),
    'result_count': results, 'results_unchanged': results == old_results,
    'old_four_unknown_unchanged': unknown == old_unknown, 'other_unknown_count': len(unknown),
    'original_error_unchanged': current.get('error') == job.get('error'),
    'deadline_unchanged': current['deadline_utc'] == job['deadline_utc'],
    'usage_unchanged': current.get('usage') == job.get('usage'),
    'runs_unchanged': current.get('run_ids') == job.get('run_ids'),
    'model_called': False, 'outbox_inserted': False, 'automatic_retry': False}
(HERE / 'closeout-applied.json').write_text(json.dumps(report, indent=2))
print(json.dumps(report))
