"""Incident-only inferred closeout preserves costs and never creates another attempt."""
import copy
from datetime import datetime, timezone
import unittest
from unittest.mock import Mock
from services.workbench.structure_local_closeout import (
    JOB, SESSION, TEMPLATE, SOURCE_REVISION, SOURCE_SHA, RUNNER_SHA, CODE, digest, closeout_snapshot)
from services.workbench.structure_local_closeout_repository import apply_local_closeout


def fixture():
    job = {'job_id': JOB, 'job_kind': 'template_parse', 'exam_id': 'template-parse:' + JOB, 'template_id': TEMPLATE,
        'workbench_session_id': SESSION, 'source_revision': SOURCE_REVISION,
        'planned_calls': 1, 'version': 7, 'status': 'RECONCILING', 'stage': 'reconciling',
        'error_code': 'HERMES_UPSTREAM_RESULT_UNKNOWN', 'error': 'prior safe error',
        'usage_status': 'unknown', 'usage': {}, 'run_ids': [], 'activity': [],
        'output_mode': 'structure_only', 'started_at': '2026-10-21T09:51:51.210937+00:00',
        'deadline_utc': '2026-10-21T09:50:42.676156+00:00', 'feedback': {'received_chars': 0}}
    session = {'session_id': SESSION, 'exam_id': SESSION, 'version': 2,
               'state': {'task': {'id': JOB, 'status': 'QUEUED'}}}
    bundle = {'assets': [{'role': 'original', 'sha256': SOURCE_SHA}]}
    return job, session, bundle


def audit_for(job, session, bundle):
    return {'classification': 'inferred_from_trusted_control_flow',
        'task_ref': 'workbench-structure-' + JOB, 'role': 'template_structure_parser', 'model': 'gpt-6.1-sol',
        'job_snapshot_sha256': digest(job), 'session_state_sha256': digest(session['state']),
        'source_bundle_sha256': digest(bundle), 'source_revision': SOURCE_REVISION,
        'runner_sha256': RUNNER_SHA, 'before_unique_queued_outbox': 107,
        'before_worker_count': 0, 'control_flow_guard_verified': True}


class CloseoutTests(unittest.TestCase):
    def test_exact_incident_only_preserves_original_unknown_cost_and_error(self):
        job, session, bundle = fixture()
        before = copy.deepcopy((job, session, bundle))
        result = closeout_snapshot(job, session, bundle, audit_for(job, session, bundle))
        self.assertEqual(result['status'], 'FAILED')
        self.assertEqual(result['error_code'], CODE)
        self.assertEqual(result['version'], 8)
        for field in ['error', 'deadline_utc', 'usage', 'usage_status', 'run_ids', 'activity']:
            self.assertEqual(result[field], job[field])
        self.assertFalse(result['local_closeout_audits'][0]['original_code_recovered'])
        self.assertFalse(result['local_closeout_audits'][0]['cost_known'])
        self.assertEqual((job, session, bundle), before)

    def test_no_other_job_version_role_source_or_positive_evidence(self):
        job, session, bundle = fixture()
        for changes in [{'job_id': 'other'}, {'version': 8}, {'planned_calls': 2},
                {'status': 'RUNNING'}, {'hermes_run_id': 'run_present'}, {'partial': True},
                {'usage': {'total_tokens': 0}}, {'provider_request_ids': ['id']},
                {'output_structure': {'present': True}}, {'activity': [{'event': 'admitted'}]},
                {'feedback': {'received_chars': 1}}, {'hermes_output_valid': False}, {'source_revision': 'changed'},
                {'started_at': '2026-10-21T09:49:00+00:00'}]:
            changed = {**job, **changes}
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                closeout_snapshot(changed, session, bundle, audit_for(changed, session, bundle))
        for changed in [{**session, 'version': 3}, {**session, 'state': {'task': {'id': 'other'}}}]:
            with self.assertRaises(ValueError):
                closeout_snapshot(job, changed, bundle, audit_for(job, changed, bundle))
        with self.assertRaises(ValueError):
            closeout_snapshot(job, session, {'assets': []}, audit_for(job, session, bundle))

    def repository(self, job, session, bundle, *, stale_job=False, outbox=None, result=None):
        conn = Mock()
        conn.__enter__ = Mock(return_value=conn)
        conn.__exit__ = Mock(return_value=False)
        tx = Mock(__enter__=Mock(), __exit__=Mock(return_value=False))
        conn.transaction.return_value = tx
        calls = []
        def execute(sql, args=None):
            calls.append(sql)
            cursor = Mock(rowcount=1)
            if 'SELECT snapshot FROM generation_jobs' in sql:
                cursor.fetchone.return_value = ({**job, 'version': 99} if stale_job else job,)
            elif 'SELECT version,snapshot,exam_id' in sql:
                cursor.fetchone.return_value = (session['version'], session['state'], session['exam_id'])
            elif 'SELECT source_revision,source_bundle' in sql:
                cursor.fetchone.return_value = (SOURCE_REVISION, bundle)
            elif 'SELECT id,event_type,dispatched_at' in sql:
                cursor.fetchall.return_value = outbox if outbox is not None else [(107, 'dispatch:1', datetime.now(timezone.utc))]
            elif 'SELECT 1 FROM generation_job_results' in sql:
                cursor.fetchone.return_value = result
            return cursor
        conn.execute.side_effect = execute
        repo = Mock()
        repo.psycopg.connect.return_value = conn
        return repo, calls

    def test_repository_locks_and_cas_without_outbox_or_external_calls(self):
        job, session, bundle = fixture()
        repo, calls = self.repository(job, session, bundle)
        result = apply_local_closeout(repo, job, session, bundle, audit_for(job, session, bundle))
        self.assertEqual(result['status'], 'FAILED')
        self.assertEqual(sum(sql.startswith('UPDATE ') for sql in calls), 2)
        self.assertFalse(any('INSERT' in sql for sql in calls))
        self.assertTrue(any('FOR UPDATE' in sql for sql in calls))

    def test_race_new_outbox_or_result_blocks_before_any_write(self):
        job, session, bundle = fixture()
        for options in [{'stale_job': True}, {'outbox': []}, {'result': (1,)}]:
            repo, calls = self.repository(job, session, bundle, **options)
            with self.assertRaises(ValueError):
                apply_local_closeout(repo, job, session, bundle, audit_for(job, session, bundle))
            self.assertFalse(any(sql.startswith('UPDATE ') for sql in calls))
