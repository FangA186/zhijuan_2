"""Repository closeout uses a matching snapshot and CAS; it never rewrites sessions."""
import copy
import unittest
from types import SimpleNamespace
from unittest.mock import MagicMock, patch
from tests import test_semantic_terminal as terminal_cases
from services.workbench.semantic_terminal import closeout_semantic_failure


class SemanticTerminalRepositoryTests(unittest.TestCase):
    def setup_case(self):
        case = terminal_cases.SemanticTerminalTests()
        case.setUp()
        case.job.update(exam_id='template-parse:job', workbench_session_id='session', template_id='template')
        self.case = case
        self.conn = MagicMock()
        self.jobs = SimpleNamespace(dsn='offline', psycopg=MagicMock())
        self.jobs.psycopg.connect.return_value.__enter__.return_value = self.conn
        self.statements = []
        self.current = copy.deepcopy(case.job)
        self.affected = 1
        def execute(sql, args=None):
            self.statements.append((sql, args))
            if sql.startswith('SELECT version,snapshot'):
                return SimpleNamespace(fetchone=lambda: (5, case.state))
            if sql.startswith('SELECT source_revision'):
                return SimpleNamespace(fetchone=lambda: (2, {}))
            if sql.startswith('SELECT snapshot'):
                return SimpleNamespace(fetchone=lambda: (self.current,))
            return SimpleNamespace(rowcount=self.affected)
        self.conn.execute.side_effect = execute

    def run_closeout(self):
        with patch('services.workbench.native_template_workflow.freeze_native', return_value={'digest': 'frozen'}):
            return closeout_semantic_failure(self.case.job, self.jobs, {}, self.case.agent, force=True)

    def test_matching_snapshot_is_updated_once_with_cas_and_session_is_read_only(self):
        self.setup_case()
        result = self.run_closeout()
        self.assertEqual(result['status'], 'FAILED')
        writes = [sql for sql, _ in self.statements if sql.startswith('UPDATE')]
        self.assertEqual(len(writes), 1)
        self.assertIn("(snapshot->>'version')::int=%s", writes[0])
        self.assertTrue(writes[0].startswith('UPDATE generation_jobs'))
        self.assertEqual(self.case.state['task']['status'], 'QUEUED')

    def test_concurrent_job_change_or_failed_cas_cannot_claim_closeout(self):
        self.setup_case()
        self.current['version'] += 1
        self.assertIsNone(self.run_closeout())
        self.assertFalse(any(sql.startswith('UPDATE') for sql, _ in self.statements))
        self.setup_case()
        self.affected = 0
        self.assertIsNone(self.run_closeout())

    def test_network_failure_keeps_reconciling_and_never_connects(self):
        self.setup_case()
        self.case.agent.adapter.get_terminal = MagicMock(side_effect=TimeoutError)
        self.assertIsNone(self.run_closeout())
        self.jobs.psycopg.connect.assert_not_called()
        self.assertEqual(self.case.job['status'], 'RECONCILING')


if __name__ == '__main__':
    unittest.main()
