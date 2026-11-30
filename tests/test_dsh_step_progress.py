import unittest

from services.agent_runtime.dsh.session_tracker import SessionTurnTracker
from services.material_understanding.runtime import UnderstandingRuntime
from services.workbench.snapshot_feedback import _safe_job_feedback


class StepProgressTests(unittest.TestCase):
    def _tracker(self):
        events = []
        tracker = SessionTurnTracker('session-1', 'task-1', events.append)
        return tracker, events

    def _step(self, tracker, step, turn=1):
        tracker.handle('session.event', {'sessionId': 'session-1', 'event': {
            'type': 'step/start', 'data': {'turn': turn, 'step': step}}})

    def test_step_start_becomes_safe_activity(self):
        tracker, events = self._tracker()
        self._step(tracker, 3)
        self.assertEqual(events, [{'event': 'activity', 'task_ref': 'task-1', 'session_id': 'session-1',
                                   'data': {'event': 'run.step', 'turn': 1, 'step': 3}}])

    def test_invalid_steps_are_ignored(self):
        tracker, events = self._tracker()
        for bad in (0, -1, 101, '3', None, True):
            self._step(tracker, bad)
        self.assertEqual(events, [])

    def test_other_sessions_are_ignored(self):
        tracker, events = self._tracker()
        tracker.handle('session.event', {'sessionId': 'other', 'event': {
            'type': 'step/start', 'data': {'turn': 1, 'step': 2}}})
        self.assertEqual(events, [])

    def test_feedback_projects_bounded_step(self):
        feedback = _safe_job_feedback({'current_step': 4, 'started_at': '2026-11-17T12:00:00+00:00'},
                                      {}, 'understanding')
        self.assertEqual(feedback['step'], 4)
        self.assertEqual(_safe_job_feedback({}, {}, 'understanding').get('step'), None)
        for bad in (0, 101, '4', True):
            self.assertIsNone(_safe_job_feedback({'current_step': bad}, {}, 'understanding').get('step'))

    def test_material_understanding_adapter_uses_32k_output_cap(self):
        runtime = UnderstandingRuntime()
        self.assertEqual(runtime.adapter.max_tokens, 32768)


if __name__ == '__main__':
    unittest.main()
