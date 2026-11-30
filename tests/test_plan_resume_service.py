"""Explicit plan reuse performs no specification update, planning or model work."""
import unittest
from unittest.mock import Mock, patch
from services.workbench.plan_resume import resume_generation_from_plan
from tests.plan_resume_fixtures import fixture, repository


class PlanResumeServiceTests(unittest.TestCase):
    def run_case(self, *, layout_ready=True, authorize=True):
        session, draft, planning, source, expected = fixture()
        repo, calls = repository(session, draft, planning, source)
        with patch('services.workbench.plan_resume.WorkbenchRepository',
                   return_value=Mock(get=Mock(return_value=session))), \
             patch('services.workbench.plan_resume.verify_current_template'), \
             patch('services.workbench.plan_resume.freeze_layout',
                   return_value=expected['reference_layout_snapshot'],
                   side_effect=None if layout_ready else ValueError('layout not ready')), \
             patch('services.workbench.plan_resume.GenerationJobService.runtime_readiness',
                   return_value={'ready': True}), \
             patch('services.workbench.plan_resume_repository.admit_plan_resume',
                   side_effect=lambda *args: args[-1]) as admit, \
             patch('services.exam.planning_service.PlanningService.start',
                   side_effect=AssertionError('must not plan')), \
             patch('services.exam.spec_service.SpecService.update_spec',
                   side_effect=AssertionError('must not alter spec')):
            if not layout_ready or not authorize:
                with self.assertRaises(ValueError):
                    resume_generation_from_plan('s', 8, 'key', 'planning-job',
                        draft['blueprint']['plan_hash'], 'native', authorize, repository=repo)
                admit.assert_not_called()
                self.assertFalse(any(sql.startswith(('INSERT', 'UPDATE')) for sql, _ in calls))
                return None
            return resume_generation_from_plan('s', 8, 'key', 'planning-job',
                draft['blueprint']['plan_hash'], 'native', True, repository=repo)

    def test_new_generation_uses_exact_frozen_plan_and_authorization(self):
        result = self.run_case()
        self.assertEqual(result['plan_snapshot'], fixture()[1]['blueprint'])
        self.assertEqual(result['generation_mode'], 'student_only')
        self.assertTrue(result['plan_resume_authorization']['authorize_generation'])
        self.assertEqual(result['tokens_used'], None)
        self.assertEqual(result['slots'][0]['status'], 'PENDING')

    def test_unready_layout_never_admits_or_plans(self):
        self.run_case(layout_ready=False)

    def test_no_explicit_teacher_authorization_never_admits(self):
        self.run_case(authorize=False)
