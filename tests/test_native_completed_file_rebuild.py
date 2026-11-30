"""An unaccepted native draft may rebuild files while approved or active work cannot."""
import copy
import unittest
from services.workbench.native_file_retry import file_retry_fields


class CompletedFileRebuildTests(unittest.TestCase):
    def setUp(self):
        self.job = {'job_id': 'j', 'status': 'COMPLETED', 'generation_mode': 'student_only',
                    'reference_layout_snapshot': {'mode': 'native'}}
        self.state = {'workflow': {'stage': 'completed', 'generation_job_id': 'j',
                      'render_fit_report': {'status': 'REVIEW', 'accepted': False}}}

    def test_explicit_rebuild_available_without_mutating_saved_job(self):
        before = copy.deepcopy((self.job, self.state))
        result = file_retry_fields(self.job, self.state)['generation_file_retry']
        self.assertTrue(result['eligible'])
        self.assertEqual(result['generation_job_id'], 'j')
        self.assertEqual((self.job, self.state), before)

    def test_approved_missing_report_and_other_job_never_gain_rebuild_authority(self):
        for patch in ({'render_fit_report': {'status': 'REVIEW', 'accepted': True}},
                      {'render_fit_report': {'status': 'PASS', 'accepted': False}},
                      {'render_fit_report': {}}, {'generation_job_id': 'other'},
                      {'stage': 'rendering'}, {'stage': 'failed', 'failed_stage': 'generation'}):
            with self.subTest(patch=patch):
                state = {'workflow': {**self.state['workflow'], **patch}}
                self.assertEqual(file_retry_fields(self.job, state), {})

    def test_active_failed_unknown_and_nonstudent_jobs_do_not_offer_file_only_rebuild(self):
        for patch in ({'status': 'RUNNING'}, {'status': 'PARTIAL_FAILED'}, {'status': 'RECONCILING'},
                      {'generation_mode': 'full'}, {'job_kind': 'planning'}):
            with self.subTest(patch=patch):
                self.assertEqual(file_retry_fields({**self.job, **patch}, self.state), {})


if __name__ == '__main__': unittest.main()
