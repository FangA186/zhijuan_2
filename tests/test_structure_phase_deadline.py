"""Queue delay must not consume a new parser phase or extend admitted total time."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from reference_code.adapter_contract import RunResult
from services.workbench.structure_deadline import phase_deadline, LocalAdmissionExpired, LOCAL_EXPIRY
from services.workbench import structure_worker
from tests.test_workbench_structure_unknown import _Jobs, _Templates


class StructurePhaseDeadlineTests(unittest.TestCase):
    def test_phase_uses_start_not_creation_and_never_exceeds_original_bound(self):
        now = datetime.now(timezone.utc)
        job = {'created_at': (now-timedelta(minutes=30)).isoformat(), 'started_at': now.isoformat(),
               'deadline_utc': (now+timedelta(hours=3)).isoformat()}
        self.assertEqual(datetime.fromisoformat(phase_deadline(job, now)), now+timedelta(minutes=12))
        job['deadline_utc'] = (now+timedelta(minutes=2)).isoformat()
        self.assertEqual(phase_deadline(job, now), job['deadline_utc'])
        self.assertEqual(phase_deadline(job, now+timedelta(seconds=30)), job['deadline_utc'])

    def test_expired_total_or_phase_fails_closed_and_semantic_is_unchanged(self):
        now = datetime.now(timezone.utc)
        for started, deadline in [(now, now-timedelta(seconds=1)),
                (now-timedelta(minutes=13), now+timedelta(hours=1))]:
            job = {'started_at': started.isoformat(), 'deadline_utc': deadline.isoformat()}
            with self.assertRaises(LocalAdmissionExpired): phase_deadline(job, now)
        self.assertEqual(phase_deadline({'semantic_rebind': True, 'deadline_utc': 'unchanged'}), 'unchanged')

    def worker(self, deadline):
        now = datetime.now(timezone.utc)
        job = {'job_id': 'job', 'job_kind': 'template_parse', 'template_id': 'template',
            'output_mode': 'structure_only', 'status': 'QUEUED', 'stage': 'queued', 'version': 1,
            'created_at': (now-timedelta(minutes=13)).isoformat(), 'deadline_utc': deadline,
            'usage_status': 'unknown', 'usage_runs': []}
        jobs = _Jobs(job)
        runtime = Mock()
        runtime.parse.return_value = RunResult('UNKNOWN', None, (), {}, 'HERMES_ADMISSION_UNKNOWN')
        with patch.object(structure_worker, 'ParseJobRepository', lambda _: jobs), \
             patch.object(structure_worker, 'TemplateDocumentRepository', lambda _: _Templates()):
            structure_worker.run_structure_parse_job('job', repository=jobs, runtime=runtime)
        return jobs.job, runtime

    def test_long_queued_inside_total_bound_reaches_single_model_admission(self):
        original = (datetime.now(timezone.utc)+timedelta(hours=2)).isoformat()
        saved, runtime = self.worker(original)
        runtime.parse.assert_called_once()
        called = runtime.parse.call_args.args[0]
        self.assertEqual(called['planned_calls'], 1)
        self.assertEqual(called['original_deadline_utc'], original)
        self.assertLessEqual(datetime.fromisoformat(called['deadline_utc']), datetime.fromisoformat(original))
        self.assertGreater(datetime.fromisoformat(called['deadline_utc']), datetime.now(timezone.utc))
        self.assertEqual(saved['status'], 'RECONCILING')

    def test_expired_total_never_calls_model_or_reconcile(self):
        saved, runtime = self.worker((datetime.now(timezone.utc)-timedelta(seconds=1)).isoformat())
        runtime.parse.assert_not_called()
        runtime.reconcile.assert_not_called()
        self.assertEqual(saved['status'], 'FAILED')
        self.assertEqual(saved['error_code'], LOCAL_EXPIRY)
        self.assertEqual(saved['usage_status'], 'unknown')
        self.assertNotIn('hermes_run_id', saved)
