import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from services.workbench.structure_repair import repair_eligibility
from services.workbench.structure_repair_policy import next_attempt, repair_allowed


class RepairPolicyTests(unittest.TestCase):
    def test_unlimited_approval_is_bound_to_exact_source_and_session(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'approval.json'
            source = {'template_id': 't1', 'workbench_session_id': 's1', 'source_revision': 'r1'}
            with patch('services.workbench.structure_repair_policy.APPROVALS', path):
                self.assertTrue(repair_allowed(source, 1))
                self.assertFalse(repair_allowed(source, 2))
                path.write_text(json.dumps([{**source, 'max_attempts': 'unlimited', 'approval_ref': 'human'}]))
                self.assertEqual(next_attempt({**source, 'repair_attempt': 3}), 4)
                for field in source:
                    self.assertFalse(repair_allowed({**source, field: 'other'}, 2))
                for attempt in (True, 0, -1, '2'):
                    self.assertFalse(repair_allowed(source, attempt))

    def test_approval_never_replays_unknown_or_active_run(self):
        job = {'status': 'FAILED', 'output_mode': 'structure_only', 'hermes_native_status': 'completed',
            'hermes_run_id': 'run_1', 'repair_attempt': 1}
        with patch('services.workbench.structure_repair_policy.repair_allowed', return_value=True):
            self.assertTrue(repair_eligibility(job)['eligible'])
            for status in ('RUNNING', 'QUEUED', 'RECONCILING', 'COMPLETED', 'CANCELLED'):
                self.assertFalse(repair_eligibility({**job, 'status': status})['eligible'])
            self.assertFalse(repair_eligibility({**job, 'hermes_native_status': 'running'})['eligible'])
            self.assertFalse(repair_eligibility({**job, 'stop_requested': True})['eligible'])

    def test_corrupt_or_unapproved_configuration_fails_closed(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'approval.json'
            with patch('services.workbench.structure_repair_policy.APPROVALS', path):
                for content in ('not json', '{}', '[{}]', '[{"max_attempts":"unlimited"}]'):
                    path.write_text(content)
                    self.assertFalse(repair_allowed({}, 2))
