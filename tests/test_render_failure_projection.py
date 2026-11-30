import unittest
from unittest.mock import Mock
from services.workbench.render_failure_projection import render_failure_task


class RenderFailureProjectionTests(unittest.TestCase):
    def test_completed_questions_do_not_remain_running_after_local_render_failure(self):
        repo=Mock();repo.jobs.get_by_job_id.return_value={'status':'COMPLETED','completed_slots':27,'total_slots':27}
        result=render_failure_task(repo,{'generation_job_id':'j'},ValueError('NATIVE_LINEBOX_PROBE_TEXT_CHANGED'))
        self.assertEqual(result['status'],'FAILED');self.assertEqual(result['stage'],'rendering')
        self.assertEqual(result['completed_slots'],27)
        self.assertEqual(result['error_code'],'NATIVE_LINEBOX_PROBE_TEXT_CHANGED')

    def test_unknown_running_or_unavailable_execution_is_not_relabelled_failed(self):
        repo=Mock()
        for status in ['RUNNING','RECONCILING','QUEUED']:
            repo.jobs.get_by_job_id.return_value={'status':status}
            self.assertIsNone(render_failure_task(repo,{'generation_job_id':'j'},ValueError('private text')))
        repo.jobs.get_by_job_id.side_effect=OSError('unavailable')
        self.assertIsNone(render_failure_task(repo,{'generation_job_id':'j'},ValueError('private text')))

    def test_arbitrary_exception_text_does_not_enter_public_task(self):
        repo=Mock();repo.jobs.get_by_job_id.return_value={'status':'COMPLETED'}
        result=render_failure_task(repo,{'generation_job_id':'j'},ValueError('PRIVATE_SOURCE'))
        self.assertNotIn('PRIVATE_SOURCE',str(result))
