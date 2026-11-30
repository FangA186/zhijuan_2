import unittest
from services.workbench.guidance import derive_session_guidance
from tests.test_template_completion import completion_fixture


class LayoutBlockedGuidanceTests(unittest.TestCase):
    def test_missing_layout_is_not_presented_as_missing_teacher_requirements(self):
        structure, _ = completion_fixture()
        data = {'state': {'structure': structure, 'workflow': {'stage': 'blocked', 'failure_reason': 'LAYOUT_NOT_LOCKED'}},
                'files': [{'kind': 'original'}], 'messages': []}
        task = {'status': 'COMPLETED', 'stage': 'planning'}
        result = derive_session_guidance(data, {}, task, {'stage': 'blocked'})
        self.assertEqual(result['stage'], 'blocked')
        self.assertEqual(result['status_label'], '等待参考版式处理')
        data['state']['reference_layout'] = {'status': 'REVIEW_REQUIRED'}
        self.assertEqual(derive_session_guidance(data, {}, task, {'stage': 'blocked'})['stage'], 'blocked')
        data['state']['reference_layout'] = {'status': 'LOCKED'}
        self.assertEqual(derive_session_guidance(data, {}, task, {'stage': 'blocked'})['stage'], 'ready_for_input')

    def test_other_blockers_are_not_silently_reclassified_as_layout(self):
        structure, _ = completion_fixture()
        data = {'state': {'structure': structure, 'workflow': {'stage': 'blocked', 'failure_reason': 'SPEC_CHANGED'}},
                'files': [{'kind': 'original'}], 'messages': []}
        result = derive_session_guidance(data, {}, {'status': 'COMPLETED'}, {'stage': 'blocked'})
        self.assertEqual(result['stage'], 'ready_for_input')
