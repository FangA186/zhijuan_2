from copy import deepcopy
from unittest import TestCase
from services.draft_first.reference_policy import prepare_reference_contract
from services.draft_first.layout_only_input import layout_only_author_payload


class BlankLayoutReferenceTests(TestCase):
    def test_teacher_declared_layout_has_no_placeholder_question_contract(self):
        structure = {'template_id': 't', 'layout': {'columns': 2}, 'sections': [
            {'id': 's1', 'title': '选择题（共48分）', 'questions': [
                {'id': 'q1', 'kind': 'single_choice', 'number_label': '1', 'children': []}]},
            {'id': 's2', 'title': '非选择题（共52分）', 'questions': [
                {'id': 'q25', 'kind': 'fill_blank', 'number_label': '25', 'children': []}]}],
            'unresolved': [{'field': 'q1.prompt', 'reason': '题干与选项缺失'},
                           {'field': 'sections[1].questions', 'reason': '26至32未出现在段落中'}]}
        original = deepcopy(structure)
        self.assertEqual(prepare_reference_contract(structure, 'layout_only'), [])
        # Existing reference-paper behavior remains distinct and explicit.
        self.assertEqual(len(prepare_reference_contract(structure, 'declared_slots')), 2)
        payload = {'spec': {'content_outline': {'reference_content_mode': 'layout_only'}},
                   'sources': [{'text': '25道单选、5—6道主观材料题', 'origin': 'teacher'}],
                   'reference_structure': structure}
        result = layout_only_author_payload(payload)
        self.assertNotIn('reference_structure', result)
        self.assertNotIn('questions', str(result['reference_layout_context']))
        self.assertEqual(result['reference_layout_context']['layout'], {'columns': 2})
        self.assertEqual(result['sources'], payload['sources'])
        self.assertEqual(structure, original)
        self.assertIn('reference_structure', payload)

    def test_layout_choice_does_not_bypass_unread_source_or_change_legacy_mode(self):
        structure = {'sections': [], 'unresolved': [{'field': 'missing_pages', 'reason': '第2页未读取'}]}
        with self.assertRaisesRegex(ValueError, '完整识别'):
            prepare_reference_contract(structure, 'layout_only')
        payload = {'spec': {}, 'reference_structure': {'sections': []}}
        self.assertIs(layout_only_author_payload(payload), payload)
        with self.assertRaises(ValueError):
            prepare_reference_contract({}, 'unknown')

    def test_latest_count_confirmation_is_separate_and_bounded(self):
        from services.draft_first.layout_only_input import confirmed_requirements
        text = '25道单选＋6道主观题（26—31），主观题按3道独立＋3道同主题不同材料分组'
        sources = confirmed_requirements({'reference_question_policy': 'layout_only', 'content_requirements': text})
        self.assertEqual(sources[0]['text'], text)
        self.assertIn('本次确认为准', sources[0]['origin'])
        with self.assertRaises(ValueError):
            confirmed_requirements({'content_requirements': text})
        with self.assertRaises(ValueError):
            confirmed_requirements({'reference_question_policy': 'layout_only', 'content_requirements': 'x'*6001})
