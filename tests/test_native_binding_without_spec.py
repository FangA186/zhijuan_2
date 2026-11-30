"""Binding can precede specification, but absence itself is frozen and guarded."""
import unittest
from unittest.mock import Mock, patch
from services.workbench.native_binding_service import request_native_binding
from services.workbench.native_binding_jobs import assert_frozen
from services.template_documents.jobs import ParseJobRepository
from tests.native_binding_fixtures import fixture, repository


class BindingBeforeSpecTests(unittest.TestCase):
    def setup_absent(self):
        job, session, source, draft = fixture()
        repo, calls = repository(job, session, source, draft)
        conn = repo.psycopg.connect.return_value
        execute = conn.execute.side_effect
        def absent(sql, args=None):
            cursor = execute(sql, args)
            if 'SELECT state FROM generation_exam_state' in sql:
                cursor.fetchone.return_value = None
            return cursor
        conn.execute.side_effect = absent
        return job, session, repo, conn, execute

    def test_new_binding_freezes_absence_without_fabricating_a_spec(self):
        _, session, repo, _, _ = self.setup_absent()
        jobs = Mock(find_request_key=Mock(return_value=None))
        jobs.new_job.side_effect = ParseJobRepository.new_job
        with patch('services.workbench.native_binding_service.ParseJobRepository', return_value=jobs), \
             patch('services.workbench.native_binding_service.WorkbenchRepository', return_value=Mock(get=Mock(return_value=session))), \
             patch('services.workbench.native_template_workflow.native_source', return_value=b'original'), \
             patch('services.workbench.native_binding_jobs.admit_native_binding', side_effect=lambda *args: args[-1]):
            result = request_native_binding('session', 8, 'early-binding', True, repository=repo)
        self.assertIsNone(result['native_frozen_draft'])
        self.assertIsNone(result['frozen_spec_revision'])

    def test_a_spec_created_during_binding_invalidates_frozen_absence(self):
        job, _, _, conn, original_execute = self.setup_absent()
        job['native_frozen_draft'] = None
        with patch('services.workbench.native_template_workflow.native_source', return_value=b'original'):
            assert_frozen(conn, job)
            conn.execute.side_effect = original_execute
            with self.assertRaisesRegex(ValueError, '已变化'):
                assert_frozen(conn, job)


if __name__ == '__main__': unittest.main()
