"""Content-free fake persistence for student failed-slot retry admission."""
import copy
from types import SimpleNamespace
from unittest.mock import MagicMock


def fixtures():
    spec = {'generation_mode': 'student_only'}
    plan = {'confirmed': True, 'plan_hash': 'frozen'}
    job = {'job_id': 'j', 'exam_id': 's', 'version': 20, 'revision': 1, 'spec_revision': 2,
        'generation_mode': 'student_only', 'spec_snapshot': spec, 'plan_snapshot': plan,
        'workbench_session_id': 's', 'status': 'PARTIAL_FAILED', 'completed_slots': 3,
        'reference_layout_snapshot': {'mode': 'native'}, 'usage_status': 'PARTIAL_UNKNOWN',
        'tokens_used': None, 'activity': [{'kind': 'old-safe-metadata'}],
        'slots': [{'slot_id': 'good1', 'status': 'READY'}, {'slot_id': 'good2', 'status': 'REVIEW_REQUIRED'},
                  {'slot_id': 'bad', 'status': 'FAIL', 'failure': {'code': 'HERMES_FAILED', 'phase': 'author'}}],
        'run_refs': {'bad': {'author': {'task_ref': 'j:bad:author', 'run_id': 'run_bad123456',
                                     'state': 'activity', 'usage': {}}}}, 'error': None, 'error_code': None}
    session = {'session_id': 's', 'exam_id': 's', 'version': 8,
               'state': {'task': {'id': 'j'}, 'workflow': {'generation_job_id': 'j', 'stage': 'failed',
                                                        'generation_mode': 'student_only'}}}
    native = {'run_id': 'run_bad123456', 'model': 'model', 'status': 'failed', 'completed': False,
              'partial': False, 'interrupted': False, 'usage': None}
    transport = MagicMock()
    transport._request.return_value = SimpleNamespace(status_code=200, json=lambda: native)
    return job, session, native, transport


class Repository:
    def __init__(self, job, session, results=None):
        self.job, self.session = copy.deepcopy(job), copy.deepcopy(session)
        self.results, self.writes, self.cas_count = results or {}, [], 1
        self.dsn, self.psycopg = 'fake', MagicMock()
        self.conn = MagicMock()
        self.psycopg.connect.return_value.__enter__.return_value = self.conn
        self.conn.execute.side_effect = self.execute
        self.draft = {'spec_revision': job['spec_revision'], 'spec': job['spec_snapshot'], 'blueprint': job['plan_snapshot']}
    def get_by_job_id(self, _): return copy.deepcopy(self.job)
    def execute(self, sql, args=None):
        if sql.startswith('SELECT snapshot'):
            return SimpleNamespace(fetchone=lambda: (copy.deepcopy(self.job),))
        if sql.startswith('SELECT version,snapshot'):
            return SimpleNamespace(fetchone=lambda: (self.session['version'], self.session['state'], self.session['exam_id']))
        if sql.startswith('SELECT state'):
            return SimpleNamespace(fetchone=lambda: (self.draft,))
        if sql.startswith('SELECT spec_revision'):
            return SimpleNamespace(fetchone=lambda: (self.draft['spec_revision'],))
        if sql.startswith('SELECT slot_id'):
            rows = [(k, v['candidate'], v['validation'], v['revision']) for k, v in self.results.items()]
            return SimpleNamespace(fetchall=lambda: rows)
        if sql.startswith('SELECT content_hash'):
            return SimpleNamespace(fetchone=lambda: None)
        if sql.startswith(('UPDATE', 'INSERT')):
            self.writes.append((sql, args))
        return SimpleNamespace(rowcount=self.cas_count)
