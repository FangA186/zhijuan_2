"""Eligibility is server-derived, content-free and never mutates session or starts calls."""
import copy
import unittest
from unittest.mock import patch
from services.workbench.native_binding_projection import binding_actions
from tests.plan_resume_fixtures import fixture, repository


class NativeBindingProjectionTests(unittest.TestCase):
    def test_original_binding_eligible_without_fabricating_readiness_or_native_record(self):
        session, draft, planning, source, _ = fixture()
        before = copy.deepcopy(session)
        repo, calls = repository(session, draft, planning, source)
        with patch('services.workbench.native_template_workflow.native_source', return_value=b'original'):
            actions = binding_actions(session, planning, repo)
        self.assertTrue(actions['native_binding']['eligible'])
        self.assertFalse(actions['plan_resume']['eligible'])
        self.assertEqual(session, before)
        self.assertFalse(any(sql.startswith(('UPDATE', 'INSERT')) for sql, _ in calls))

    def test_native_readiness_and_completed_plan_produce_exact_safe_resume_identity(self):
        session, draft, planning, source, _ = fixture()
        session['state']['native_template'] = {'trusted': True}
        repo, _ = repository(session, draft, planning, source)
        with patch('services.workbench.native_binding_projection.freeze_layout', return_value={'mode': 'native'}), \
             patch('services.exam.template_generation.verify_current_template'):
            result = binding_actions(session, planning, repo)
        self.assertFalse(result['native_binding']['eligible'])
        self.assertTrue(result['plan_resume']['eligible'])
        self.assertEqual(result['plan_resume']['plan_hash'], draft['blueprint']['plan_hash'])
        self.assertEqual(result['plan_resume']['layout_mode'], 'native')
        self.assertNotIn('spec', str(result.keys()))

    def test_unknown_active_or_failed_lookup_does_not_offer_new_post(self):
        session, draft, planning, source, _ = fixture()
        for status in ['QUEUED', 'RUNNING', 'RECONCILING', 'UNKNOWN']:
            repo, _ = repository(session, draft, planning, source)
            result = binding_actions(session, {**planning, 'status': status}, repo)
            self.assertFalse(result['native_binding']['eligible'])
            self.assertFalse(result['plan_resume']['eligible'])
        repo, _ = repository(session, draft, planning, source)
        repo.psycopg.connect.side_effect = RuntimeError('not ready')
        result = binding_actions(session, planning, repo)
        self.assertFalse(result['native_binding']['eligible'])

    def test_only_current_bootstrap_exposes_safely_parsed_real_timestamps(self):
        session, draft, planning, source, _ = fixture()
        job = {'job_id': 'binding', 'native_bootstrap': True, 'status': 'RUNNING',
            'stage': 'parsing', 'started_at': '2026-10-22T00:00:00Z', 'updated_at': 'invalid'}
        repo, _ = repository(session, draft, planning, source)
        value = binding_actions(session, job, repo)['native_binding']
        self.assertEqual(value['started_at'], '2026-10-22T00:00:00+00:00')
        self.assertIsNone(value['updated_at'])
        self.assertNotIn('output', value)
