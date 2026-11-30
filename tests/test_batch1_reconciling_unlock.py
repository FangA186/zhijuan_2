"""Batch 1 tests for RECONCILING terminal settlement and expired archival unlock."""
import json
from unittest.mock import Mock

from services.draft_first.repository_jobs import DraftJobMixin
from services.material_understanding.repository import UnderstandingRepository
from services.workbench.control_reconcile import reconcile_interrupt
from services.workbench.repository import WorkbenchConflict
from tests.workbench_control_fixture import ControlFixture


class ReconcilingUnlockTests(ControlFixture):
    def _seed_reconciling(self, *, job_kind='draft_generation', deadline='2000-01-01T00:00:00+00:00',
                          control_interrupt=False, active_request=None):
        extra = {'deadline_utc': deadline}
        if control_interrupt:
            extra['control_interrupt'] = True
        if active_request:
            extra['active_request'] = active_request
        if job_kind == 'material_understanding':
            extra['run_ids'] = [self.jid + ':understanding:1']
        job = self.seed('RECONCILING', job_kind=job_kind, **extra)
        with self.db.connect() as conn:
            conn.execute("UPDATE generation_jobs SET snapshot=snapshot - 'workbench_session_id' || %s::jsonb WHERE snapshot->>'job_id'=%s",
                         (json.dumps({'session_id': self.sid} if job_kind.startswith('draft_') else {'workbench_session_id': self.sid}), self.jid))
            state = {'task': {'id': self.jid, 'kind': job_kind, 'status': 'RECONCILING', 'stage': 'reconciling'},
                     'workflow': {'stage': 'reconciling'}}
            if job_kind == 'material_understanding':
                state['material_understanding'] = {'id': self.jid, 'status': 'RECONCILING'}
            else:
                state['draft_first'] = {'status': 'RECONCILING', 'job_id': self.jid, 'job_status': 'RECONCILING',
                                        'content_revision': 0, 'scoring_revision': 0}
            conn.execute('UPDATE workbench_sessions SET snapshot=%s::jsonb WHERE session_id=%s',
                         (json.dumps(state), self.sid))
        return self.jobs.get_by_job_id(self.jid)

    def test_non_interrupted_reconciling_settles_to_failed_without_replay(self):
        job = self._seed_reconciling(
            job_kind='draft_generation',
            active_request={'task_ref': self.jid + ':draft:1'},
        )
        adapter = Mock()
        adapter.get_terminal.return_value = {'run_id': self.jid + ':draft:1', 'status': 'failed', 'usage': {'total_tokens': 12}}
        reconcile_interrupt(self.sid, control=self.control, adapter=adapter)
        adapter.get_terminal.assert_called_once_with(self.jid + ':draft:1')
        settled = self.jobs.get_by_job_id(self.jid)
        self.assertEqual(settled['status'], 'FAILED')
        self.assertEqual(settled['reconcile_receipts'][0]['status'], 'failed')
        session = self.repo.get(self.sid)
        self.assertEqual(session['state']['task']['status'], 'FAILED')
        self.assertEqual(session['state']['draft_first']['job_status'], 'FAILED')

    def test_expired_reconciling_unlocks_and_fences_late_worker_completion(self):
        job = self._seed_reconciling(job_kind='draft_generation', deadline='2000-01-01T00:00:00+00:00')
        self.control.mutate(self.sid, 1, 'arch-1', 'archive-reconciling', {})
        fenced = self.jobs.get_by_job_id(self.jid)
        self.assertEqual(fenced['status'], 'RECONCILING')
        self.assertTrue(fenced['archived_by_session'])
        state = self.repo.get(self.sid)['state']
        self.assertNotIn('task', state)
        self.assertEqual(state['draft_first']['job_status'], 'ARCHIVED')
        self.assertEqual(state['archived_reconciling_jobs'][0]['job_id'], self.jid)

        DraftJobMixin.finish_job(self.jobs_wrapper(), job, 'FAILED', 'late error')
        self.assertNotIn('task', self.repo.get(self.sid)['state'])

    def test_unexpired_reconciling_cannot_be_archived(self):
        self._seed_reconciling(job_kind='material_understanding', deadline='2099-01-01T00:00:00+00:00')
        with self.assertRaises(WorkbenchConflict):
            self.control.mutate(self.sid, 1, 'arch-live', 'archive-reconciling', {})

    def test_archived_material_understanding_blocks_late_finish(self):
        job = self._seed_reconciling(job_kind='material_understanding', deadline='2000-01-01T00:00:00+00:00')
        self.control.mutate(self.sid, 1, 'arch-mu', 'archive-reconciling', {})
        self.assertEqual(self.repo.get(self.sid)['state']['material_understanding']['status'], 'PENDING')
        self.assertFalse(UnderstandingRepository(self.jobs).finish(job, 'COMPLETED', {'values': {'title': 'late'}}))

    def jobs_wrapper(self):
        obj = DraftJobMixin()
        obj.jobs, obj.dsn, obj.psycopg = self.jobs, self.jobs.dsn, self.db
        obj._lock = lambda conn, sid: conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s,0))', ('draft-first:' + sid,))
        return obj
