"""Missing session task can recover only its own workflow's generation projection."""
import unittest
from unittest.mock import patch

from services.workbench.snapshot import snapshot


class WorkbenchResumeSnapshotTests(unittest.TestCase):
    def read_snapshot(self, exam_id='exam'):
        data = {'session_id': 'session', 'exam_id': 'exam', 'title': '试卷', 'version': 21,
            'updated_at': '2026-10-14', 'messages': [], 'files': [],
            'state': {'task': None, 'workflow': {'stage': 'reconciling', 'generation_job_id': 'job'}}}
        job = {'job_id': 'job', 'exam_id': exam_id, 'status': 'QUEUED', 'slots': [
            {'slot_id': 'ready', 'status': 'READY', 'child_slots': [{} for _ in range(11)]},
            {'slot_id': 'remaining', 'status': 'PENDING'}]}
        with patch('services.workbench.snapshot.WorkbenchRepository') as repo, \
                patch('services.workbench.snapshot.SpecService.get_spec', return_value={}), \
                patch('services.workbench.snapshot.PostgresJobRepository') as jobs, \
                patch('services.workbench.snapshot.generation_capability', return_value=(False, 'waiting')), \
                patch('services.workbench.guidance.derive_session_guidance', return_value={}):
            repo.return_value.get.return_value = data
            repo.return_value.undoable.return_value = None
            jobs.return_value.get_by_job_id.return_value = job
            result = snapshot('session')
            self.assertIsNone(data['state']['task'])
            jobs.return_value.get_by_job_id.assert_called_once_with('job')
            return result

    def test_task_recovers_from_bound_generation_job(self):
        task = self.read_snapshot()['task']
        self.assertEqual(task['id'], 'job')
        self.assertEqual(task['status'], 'QUEUED')
        self.assertEqual(task['stage'], 'generation')
        self.assertEqual(task['completed_questions'], 11)

    def test_other_exam_cannot_supply_task_projection(self):
        self.assertIsNone(self.read_snapshot('another-exam')['task'])
