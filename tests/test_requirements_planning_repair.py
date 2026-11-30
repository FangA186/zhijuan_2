import copy
import unittest
from unittest.mock import Mock
from reference_code.adapter_contract import RunResult
from services.requirements.planning_repair import repair_plan
from tests.test_planner_agent import fixture, MemoryRepo


class PlanningRepairTests(unittest.TestCase):
    def setUp(self):
        spec, skeleton, self.design = fixture()
        self.repo = MemoryRepo({'job_id': 'test', 'status': 'RUNNING', 'version': 1,
                                'spec_snapshot': spec, 'skeleton': skeleton})
        self.adapter = Mock()
        self.bad = copy.deepcopy(self.design)
        self.bad['conflicts'] = ['合成冲突']

    def run_repair(self):
        return repair_plan(self.repo, self.repo.job, self.bad, self.adapter, lambda: False)

    def test_repair_must_pass_the_original_blueprint_validation(self):
        self.adapter.run_stage.return_value = RunResult('SUCCEEDED', {
            'business_changes': False, 'questions': [], 'blueprint': self.design}, (), {}, None)
        job, result = self.run_repair()
        self.assertIsNotNone(result)
        self.assertEqual(job['planning_repair']['status'], 'VALIDATED')
        self.assertEqual(self.adapter.run_stage.call_count, 1)

    def test_business_change_waits_for_teacher(self):
        self.adapter.run_stage.return_value = RunResult('SUCCEEDED', {
            'business_changes': True, 'questions': ['是否调整分值？'], 'requirements_proposal': None}, (), {}, None)
        job, result = self.run_repair()
        self.assertIsNone(result)
        self.assertEqual(job['status'], 'PAUSED')
        self.assertEqual(job['planning_repair']['status'], 'NEEDS_CONFIRMATION')

    def test_unknown_result_is_not_retried(self):
        self.adapter.run_stage.return_value = RunResult('UNKNOWN', None, (), {}, 'unknown')
        job, result = self.run_repair()
        self.assertIsNone(result)
        self.assertEqual(job['status'], 'RECONCILING')
        self.assertEqual(self.adapter.run_stage.call_count, 1)

    def test_repeated_bad_candidate_stops(self):
        self.adapter.run_stage.return_value = RunResult('SUCCEEDED', {
            'business_changes': False, 'questions': [], 'blueprint': self.bad}, (), {}, None)
        job, result = self.run_repair()
        self.assertIsNone(result)
        self.assertEqual(job['planning_repair']['status'], 'NO_PROGRESS')
        self.assertEqual(self.adapter.run_stage.call_count, 1)
