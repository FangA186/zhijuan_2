"""Transactional native admission preserves full legacy layout guarding."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from services.api.job_native_admission import assert_native_job_snapshot
from services.api.job_repository_reads import JobRepositoryReadMixin
from services.workbench.native_template_workflow import compile_proposal, freeze_native
from tests.test_native_template_workflow import fixture


class NativeJobAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.raw, self.bundle, structure, proposal = fixture()
        self.patch = patch('services.workbench.native_template_workflow.TemplateFileStore',
            return_value=Mock(read=Mock(return_value=self.raw)))
        self.patch.start(); self.addCleanup(self.patch.stop)
        record = compile_proposal(self.bundle, structure, proposal)
        self.state = {'structure': structure, 'native_template': record}
        self.job = {'exam_id': 'exam1', 'job_id': 'job1', 'version': 1, 'spec_revision': 2,
            'revision': 3, 'generation_mode': 'student_only',
            'spec_snapshot': {'generation_mode': 'student_only'},
            'plan_snapshot': {'plan_hash': 'plan1'}, 'workbench_session_id': 'session1',
            'reference_layout_snapshot': freeze_native(record, structure, self.bundle)}
        self.conn = MagicMock()
        self.conn.__enter__.return_value = self.conn
        self.conn.execute.side_effect = self.execute
        self.repo = SimpleNamespace(dsn='fixture', psycopg=SimpleNamespace(connect=lambda _: self.conn))

    def execute(self, query, params=None):
        if 'SELECT spec_revision' in query: row = (2,)
        elif 'SELECT exam_id,snapshot' in query: row = ('exam1', self.state)
        elif 'SELECT source_bundle' in query: row = (self.bundle,)
        elif 'SELECT state' in query: row = ({'blueprint': {'confirmed': True, 'spec_revision': 2,
            'revision': 3, 'plan_hash': 'plan1'}},)
        else: row = None
        return Mock(fetchone=Mock(return_value=row))

    def test_real_manifest_native_transaction_admits_and_locks_workbench_and_source(self):
        saved = JobRepositoryReadMixin.create(self.repo, self.job)
        self.assertEqual(saved, self.job)
        queries = [call.args[0] for call in self.conn.execute.call_args_list]
        self.assertTrue(any('workbench_sessions' in query and 'FOR UPDATE' in query for query in queries))
        self.assertTrue(any('source_bundle' in query and 'FOR SHARE' in query for query in queries))
        self.assertTrue(any('generation_job_outbox' in query for query in queries))

    def test_native_full_or_inconsistent_mode_fails_before_any_job_write(self):
        for spec_mode, job_mode in [('full', 'full'), ('full', 'student_only')]:
            job = copy.deepcopy(self.job)
            job['generation_mode'] = job_mode
            job['spec_snapshot']['generation_mode'] = spec_mode
            self.conn.reset_mock()
            with self.assertRaises((ValueError, RuntimeError)):
                JobRepositoryReadMixin.create(self.repo, job)
            self.assertFalse(any('INSERT INTO' in c.args[0] for c in self.conn.execute.call_args_list))

    def test_every_frozen_identity_and_unknown_extra_key_fail_closed(self):
        for key in ('template_id', 'source_sha256', 'manifest_digest', 'structure_digest',
                'structure_version', 'semantic_digest', 'unexpected'):
            job = copy.deepcopy(self.job)
            job['reference_layout_snapshot'][key] = 'tampered'
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                assert_native_job_snapshot(self.conn, job, self.state)

    def test_native_record_source_validation_and_structure_mutations_fail(self):
        for target, key in [('system_validation', 'renderer_version'),
                ('system_validation', 'source_validation_digest'),
                ('system_validation', 'publication_approved'), ('manifest', 'source_sha256')]:
            state = copy.deepcopy(self.state)
            state['native_template'][target][key] = 'tampered'
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                assert_native_job_snapshot(self.conn, self.job, state)
        state = copy.deepcopy(self.state); state['structure']['version'] += 1
        with self.assertRaises(RuntimeError):
            assert_native_job_snapshot(self.conn, self.job, state)

    def test_legacy_unlocked_still_rejected(self):
        job = copy.deepcopy(self.job)
        job['reference_layout_snapshot'] = {'template_id': 't1'}
        with self.assertRaisesRegex(RuntimeError, 'Reference layout changed'):
            JobRepositoryReadMixin.create(self.repo, job)
