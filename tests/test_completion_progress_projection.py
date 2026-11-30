import unittest
from unittest.mock import Mock, patch
from services.workbench.completion_projection import project_completion_task, completion_workflow
from services.workbench.snapshot import snapshot
from services.workbench.guidance import derive_session_guidance


class CompletionProjectionTests(unittest.TestCase):
    def job(self, **changes):
        return {'job_id': 'j', 'job_kind': 'workbench_message', 'session_id': 's', 'exam_id': 'workbench:j',
            'status': 'RUNNING', 'stage': 'planning', 'message_id': 'guidance:key:template-completion',
            'started_at': '2026-10-21T14:07:52+00:00', 'created_at': '2026-10-21T14:07:50+00:00',
            'updated_at': '2026-10-21T14:08:00+00:00', 'template_completion': {'PRIVATE': 'SECRET'},
            'hermes_run_id': 'run_123456789', 'error': 'PRIVATE', **changes}

    def session(self):
        return {'session_id': 's', 'exam_id': 's', 'title': 'test', 'version': 4, 'updated_at': 'now',
            'state': {'task': {'id': 'j'}, 'workflow': {'stage': 'specification', 'summary': 'pending'}},
            'messages': [], 'files': []}

    def test_bound_metadata_is_public_without_private_input_or_fake_questions(self):
        value = project_completion_task(self.job(), self.session(), 'j')
        self.assertEqual(value['kind'], 'template_completion')
        self.assertEqual(value['message_id'], 'guidance:key:template-completion')
        self.assertIsNone(value['progress'])
        self.assertNotIn('total_questions', value)
        self.assertEqual(value['run_id'], 'run_123456789')
        self.assertNotIn('PRIVATE', str(value))
        self.assertNotIn('SECRET', str(value))

    def test_foreign_job_or_session_and_malformed_identity_are_rejected(self):
        for changed in [{'session_id': 'foreign'}, {'exam_id': 'foreign'}, {'job_id': 'other'},
                        {'template_completion': None}, {'job_kind': 'planning'}]:
            self.assertIsNone(project_completion_task(self.job(**changed), self.session(), 'j'))
        self.assertIsNone(project_completion_task(self.job(message_id='PRIVATE\nbody'), self.session(), 'j')['message_id'])

    def test_unknown_stays_reconciling_and_terminal_summary_does_not_say_running(self):
        task = project_completion_task(self.job(status='UNKNOWN'), self.session(), 'j')
        self.assertEqual(task['status'], 'RECONCILING')
        self.assertIn('不会自动重发', task['error'])
        task = project_completion_task(self.job(status='FAILED'), self.session(), 'j')
        self.assertIn('未完成', completion_workflow({'stage': 'specification'}, task)['summary'])

    def test_snapshot_and_guidance_expose_preparation_instead_of_actual_generation(self):
        repo = Mock(get=Mock(return_value=self.session()), undoable=Mock(return_value=None))
        with patch('services.workbench.snapshot.WorkbenchRepository', return_value=repo), \
             patch('services.workbench.snapshot.PostgresJobRepository', return_value=Mock(get_by_job_id=Mock(return_value=self.job()))), \
             patch('services.workbench.snapshot.SpecService.get_spec', return_value={}):
            view = snapshot('s')
        self.assertEqual(view['task']['kind'], 'template_completion')
        self.assertIn('尚未开始命题', view['workflow']['summary'])
        from tests.test_template_completion import completion_fixture
        data = self.session(); data['state']['structure'] = completion_fixture()[0]
        status = derive_session_guidance(data, {}, view['task'], view['workflow'])
        self.assertEqual(status['status_label'], '正在补齐题型与分值')
