"""Content-free offline semantic retry fixtures."""
import copy
from types import SimpleNamespace
from unittest.mock import MagicMock


def fixtures():
    old = {'job_id': 'old', 'exam_id': 'template-parse:old', 'job_kind': 'template_parse',
        'output_mode': 'structure_only', 'semantic_rebind': True, 'status': 'RECONCILING',
        'version': 8, 'max_calls': 1, 'planned_calls': 1, 'hermes_run_id': 'run_old123456',
        'run_ids': ['run_old123456'], 'workbench_session_id': 's', 'workbench_session_version': 5,
        'template_id': 't', 'source_revision': 2, 'semantic_frozen': {'digest': 'frozen'},
        'usage': {}, 'usage_status': 'unknown', 'error': 'old error', 'error_code': 'HERMES_UPSTREAM_RESULT_UNKNOWN'}
    state = {'task': {'id': 'old', 'status': 'QUEUED'}, 'structure': {'template_id': 't'}, 'native_template': {}}
    bundle = {'complete': True, 'errors': []}
    job = {'job_id': 'new', 'exam_id': 'template-parse:new', 'request_key': 'key', 'request_hash': 'hash',
        'job_kind': 'template_parse', 'semantic_rebind': True, 'status': 'QUEUED', 'version': 1,
        'template_id': 't', 'source_revision': 2, 'workbench_session_id': 's', 'workbench_target_version': 5,
        'workbench_session_version': 6, 'semantic_original_structure': {'template_id': 't'},
        'semantic_original_native': {}, 'semantic_frozen': {'digest': 'frozen'}, 'supersedes_job_id': 'old',
        'created_at': '2026-10-20T10:00:00+00:00', 'workbench_message_id': 'retry:key',
        'semantic_retry_authorization': {'authorize_new_call': True, 'previous_job_id': 'old',
                                         'session_version': 5, 'model_id': 'm'}}
    native = {'run_id': 'run_old123456', 'status': 'failed', 'completed': False, 'partial': False,
              'interrupted': False, 'model': 'm'}
    request = SimpleNamespace(role='template_semantic_rebind', model_id='m', max_iterations=1,
                              task_ref='workbench-structure-old')
    runtime = SimpleNamespace(_request=lambda *_: request, require_isolated_profile=lambda: None,
                              adapter=SimpleNamespace(get_terminal=MagicMock(return_value=native)))
    return old, state, bundle, job, native, runtime


class FakeJobs:
    def __init__(self, old, state, bundle, rows=None, prior=None):
        self.job, self.state, self.bundle = copy.deepcopy(old), copy.deepcopy(state), bundle
        self.rows, self.prior, self.cas_count = rows, prior, 1
        self.jobs, self.dsn, self.psycopg = self, 'offline', MagicMock()
        self.conn = MagicMock()
        self.psycopg.connect.return_value.__enter__.return_value = self.conn
        self.conn.execute.side_effect = self.execute
        self.writes = []
    def get(self, _): return copy.deepcopy(self.job)
    def replace(self, job, expected):
        if self.job['version'] != expected: raise RuntimeError('CAS conflict')
        self.job = copy.deepcopy(job)
        return copy.deepcopy(job)
    def execute(self, sql, args=None):
        if sql.startswith('SELECT snapshot') and "request_key" in sql:
            return SimpleNamespace(fetchone=lambda: self.prior)
        if sql.startswith('SELECT snapshot'):
            return SimpleNamespace(fetchall=lambda: [(r,) for r in (self.rows or [self.job])])
        if sql.startswith('SELECT version,snapshot'):
            return SimpleNamespace(fetchone=lambda: (5, self.state))
        if sql.startswith('SELECT source_revision'):
            return SimpleNamespace(fetchone=lambda: (2, self.bundle))
        if sql.startswith(('UPDATE', 'INSERT')):
            self.writes.append((sql, args))
        return SimpleNamespace(rowcount=self.cas_count)
