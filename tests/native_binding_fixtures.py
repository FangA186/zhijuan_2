"""Synthetic frozen bootstrap state and isolated repository adapter."""
import copy
import hashlib
from unittest.mock import Mock
from datetime import datetime, timedelta, timezone
from services.workbench.plan_resume_guard import digest


def fixture(status='QUEUED'):
    bundle = {'complete': True, 'errors': [], 'assets': [{'role': 'original', 'sha256': hashlib.sha256(b'original').hexdigest()}]}
    draft = {'spec_revision': 1, 'spec': {'generation_mode': 'student_only'}, 'blueprint': {'plan_hash': 'plan-hash'}}
    state = {'structure': {'template_id': 'template', 'version': 2}, 'workflow': {'stage': 'blocked'},
             'task': {'id': 'binding', 'status': 'QUEUED'}}
    job = {'job_id': 'binding', 'exam_id': 'template-parse:binding', 'job_kind': 'template_parse',
        'output_mode': 'structure_only', 'native_bootstrap': True, 'status': status, 'version': 1,
        'template_id': 'template', 'workbench_session_id': 'session', 'workbench_target_version': 8,
        'workbench_session_version': 9, 'source_revision': 'source-v1', 'request_key': 'key',
        'request_hash': 'request-hash', 'created_at': '2026-10-22T00:00:00+00:00',
        'deadline_utc': (datetime.now(timezone.utc) + timedelta(minutes=12)).isoformat(),
        'native_frozen_structure': copy.deepcopy(state['structure']), 'native_frozen_workflow': copy.deepcopy(state['workflow']),
        'native_frozen_draft': draft, 'frozen_spec_revision': 1, 'frozen_plan_hash': 'plan-hash',
        'original_sha256': hashlib.sha256(b'original').hexdigest(), 'native_source_bundle_hash': digest(bundle),
        'max_calls': 1, 'planned_calls': 1, 'usage_status': 'unknown', 'usage': {}, 'run_ids': [],
        'workbench_message_id': 'native-binding:key'}
    session = {'session_id': 'session', 'exam_id': 'session', 'version': 8, 'state': state}
    return job, session, ('source-v1', bundle), draft


def repository(job, session, source, draft, *, history=None, prior=None, changed=False, adoption=False):
    conn = Mock()
    conn.__enter__ = Mock(return_value=conn); conn.__exit__ = Mock(return_value=False)
    conn.transaction.return_value = Mock(__enter__=Mock(), __exit__=Mock(return_value=False))
    calls = []
    def execute(sql, args=None):
        calls.append((sql, args))
        cursor = Mock(rowcount=1)
        if "snapshot->>'request_key'" in sql:
            cursor.fetchone.return_value = (prior,) if prior else None
        elif 'SELECT version,snapshot,exam_id' in sql:
            cursor.fetchone.return_value = (99 if changed else 9, session['state'], session['exam_id'])
        elif 'SELECT version,snapshot FROM workbench_sessions' in sql:
            cursor.fetchone.return_value = (99 if changed else session['version'], session['state'])
        elif 'SELECT source_revision,source_bundle' in sql:
            cursor.fetchone.return_value = source
        elif 'SELECT state FROM generation_exam_state' in sql:
            cursor.fetchone.return_value = (draft,)
        elif "snapshot->>'template_id'" in sql:
            cursor.fetchall.return_value = [(old,) for old in history or []]
        elif "snapshot->>'job_id'" in sql:
            cursor.fetchone.return_value = (job,)
        return cursor
    conn.execute.side_effect = execute
    repo = Mock(dsn='fake')
    repo.psycopg.connect.return_value = conn
    return repo, calls
