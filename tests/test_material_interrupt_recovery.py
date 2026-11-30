"""Interrupted material jobs keep their receipts and can release the preparation form."""
import json
from unittest.mock import Mock

from services.material_understanding.repository import UnderstandingRepository
from services.workbench.control_reconcile import reconcile_interrupt
from services.workbench.repository import WorkbenchConflict
from tests.workbench_control_fixture import ControlFixture


class MaterialInterruptTests(ControlFixture):
    def interrupt(self, deadline='2000-01-01T00:00:00+00:00'):
        job = self.seed('RUNNING', job_kind='material_understanding', deadline_utc=deadline,
                        run_ids=[self.jid + ':understanding:1'])
        with self.db.connect() as conn:
            conn.execute("UPDATE workbench_sessions SET snapshot=snapshot || %s::jsonb WHERE session_id=%s",
                         (json.dumps({'material_understanding': {'id': self.jid, 'status': 'RUNNING'}}), self.sid))
        self.control.mutate(self.sid, 1, 'interrupt', 'interrupt', {})
        return job

    def test_unknown_keeps_receipt_and_does_not_apply_late_result(self):
        job = self.interrupt()
        repo = UnderstandingRepository(self.jobs)
        self.assertFalse(repo.finish(job, 'RECONCILING'))
        adapter = Mock()
        adapter.get_terminal.return_value = None
        reconcile_interrupt(self.sid, control=self.control, adapter=adapter)
        adapter.get_terminal.assert_called_once_with(job['run_ids'][0])
        snapshot = self.jobs.get_by_job_id(self.jid)
        for _ in range(2):
            self.control.mutate(self.sid, 2, 'return', 'return-to-materials', {})
        self.assertFalse(repo.finish(job, 'COMPLETED', {'ignored': True}))
        self.assertEqual(self.jobs.get_by_job_id(self.jid), snapshot)
        state = self.repo.get(self.sid)['state']
        self.assertNotIn('task', state)
        self.assertEqual(state['material_understanding']['status'], 'PENDING')
        self.assertEqual(self.repo.get(self.sid)['messages'][0]['text'], '原要求')

    def test_worker_stop_persists_on_session_and_job(self):
        job = self.interrupt()
        job['usage_runs'] = [{'total_tokens': 33}]
        self.assertTrue(UnderstandingRepository(self.jobs).finish(job, 'CANCELLED'))
        self.assertEqual(self.repo.get(self.sid)['state']['task']['status'], 'CANCELLED')
        self.assertEqual(self.jobs.get_by_job_id(self.jid)['usage_runs'], job['usage_runs'])

    def test_read_confirmed_terminal_updates_original_session(self):
        job = self.interrupt()
        adapter = Mock()
        adapter.get_terminal.return_value = {'run_id': job['run_ids'][0], 'status': 'failed'}
        reconcile_interrupt(self.sid, control=self.control, adapter=adapter)
        self.assertEqual(self.repo.get(self.sid)['state']['interruption']['status'], 'STOPPED')
        self.assertEqual(self.jobs.get_by_job_id(self.jid)['interrupt_receipts'][0]['status'], 'failed')

    def test_live_or_unrelated_task_cannot_be_released(self):
        self.interrupt(deadline='2099-01-01T00:00:00+00:00')
        with self.assertRaises(WorkbenchConflict):
            self.control.mutate(self.sid, 2, 'return', 'return-to-materials', {})
