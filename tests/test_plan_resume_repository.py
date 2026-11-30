"""Exactly one generation/outbox; replayed UNKNOWN is never dispatched again."""
import copy
import unittest
from unittest.mock import patch
from services.workbench.plan_resume_repository import admit_plan_resume
from services.workbench.repository import WorkbenchConflict
from tests.plan_resume_fixtures import fixture, repository


class PlanResumeRepositoryTests(unittest.TestCase):
    def admit(self, values, existing=None, version=8, raced=False):
        session, draft, planning, source, job = values
        repo, calls = repository(session, draft, planning, source, existing, raced=raced)
        with patch('services.workbench.plan_resume_repository.freeze_layout',
                   return_value=job['reference_layout_snapshot']):
            result = admit_plan_resume(repo, session, version, draft, planning, source, job)
        return result, calls

    def test_new_job_outbox_and_session_link_share_transaction_without_planning(self):
        result, calls = self.admit(fixture())
        self.assertEqual(result['job_id'], 'generation')
        self.assertEqual(sum('INSERT INTO generation_jobs' in sql for sql, _ in calls), 1)
        self.assertEqual(sum('INSERT INTO generation_job_outbox' in sql for sql, _ in calls), 1)
        self.assertEqual(sum('UPDATE workbench_sessions' in sql for sql, _ in calls), 1)
        self.assertFalse(any('UPDATE generation_exam_state' in sql for sql, _ in calls))

    def test_same_key_prior_version_replays_any_state_without_writes(self):
        for status in ['QUEUED', 'RUNNING', 'RECONCILING', 'UNKNOWN', 'FAILED', 'COMPLETED']:
            values = fixture()
            previous = {**copy.deepcopy(values[-1]), 'status': status}
            result, calls = self.admit(values, previous, version=7)
            self.assertEqual(result, previous)
            self.assertFalse(any(sql.startswith(('INSERT', 'UPDATE')) for sql, _ in calls))

    def test_changed_layout_mode_key_or_snapshot_rejects_without_writes(self):
        values = fixture()
        for change in ('layout', 'mode', 'hash', 'key-conflict'):
            previous = copy.deepcopy(values[-1])
            if change == 'layout': previous['reference_layout_snapshot']['source_sha256'] = 'changed'
            if change == 'mode': previous['generation_mode'] = 'full'
            if change == 'hash': previous['plan_snapshot']['plan_hash'] = 'changed'
            if change == 'key-conflict': previous['plan_resume_authorization']['request_hash'] = 'changed'
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.admit(values, previous)

    def test_raced_session_or_stale_ifmatch_blocks_all_writes(self):
        for options in ({'raced': True}, {'version': 7}):
            with self.assertRaises(WorkbenchConflict):
                self.admit(fixture(), **options)
