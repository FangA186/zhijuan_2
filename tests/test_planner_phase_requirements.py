"""Planner phase and teacher requirements stay separate from generated workflow messages."""
import copy
import unittest
from unittest.mock import Mock, patch

from services.blueprint.planner import planning_input
from services.workbench.template_completion import queue_completion
from services.workbench.guidance_submission import submit_guidance_values
from tests.test_workbench_dynamic_structure_kind import structure


class PlannerPhaseRequirementsTests(unittest.TestCase):
    def setUp(self):
        self.session = {'session_id': 'test', 'exam_id': 'isolated', 'version': 1,
            'structure': structure((None,)), 'messages': [
                {'id': 'upload-original', 'role': 'user', 'text': '第一题书写；不要作文；课外古诗四首。'},
                {'id': 'guidance:old:template-completion', 'role': 'user', 'text': '先由规划AI补齐参考模板缺失题型和分值'},
                {'id': 'human-message', 'role': 'user', 'text': '确认题头为纠错4。'},
                {'id': 'assistant-reply', 'role': 'assistant', 'text': '已补齐。'}]}

    def test_blueprint_input_explicitly_selects_design_phase(self):
        spec = {'sections': [{'id': 's', 'topics': ['3*雨的四季']}],
                'taught_scope': {'excluded_topics': []}}
        skeleton = {'slots': [{'slot_id': 'q', 'section_id': 's', 'kind': 'short_answer'}],
                    'difficulty_distribution': {'medium': 1}}
        payload = planning_input(spec, skeleton)
        self.assertEqual(payload['phase'], 'blueprint_design')
        self.assertEqual(payload['output_schema']['properties']['template_completion']['maxItems'], 0)
        self.assertIn('不是模板字段补齐', payload['instruction'])
        self.assertIn('课文编号', payload['counting_policy']['scope_rule'])
        self.assertEqual(payload['slots'][0]['allowed_knowledge_ids'], ['3*雨的四季'])

    def test_completion_excludes_only_generated_message_ids_and_old_prompt(self):
        repo = Mock()
        before = copy.deepcopy(self.session)
        args = {'changes': {'additional_prompt': '旧污染：先补齐模板'}}
        queue_completion(repo, self.session, 'guidance:new', args, '确认生成')
        request = repo.admit_message.call_args.kwargs['template_completion']
        expected = '第一题书写；不要作文；课外古诗四首。\n确认题头为纠错4。'
        self.assertEqual(request['requirements'], expected)
        self.assertEqual(request['args']['changes']['additional_prompt'], expected)
        self.assertEqual(self.session, before)
        self.assertEqual(args['changes']['additional_prompt'], '旧污染：先补齐模板')

    def test_legacy_retry_requires_ai_interpretation_before_freezing_scope(self):
        from fastapi import HTTPException
        self.session['structure'] = structure(('single_choice',))
        self.session['state'] = {'workflow': {'draft': {'additional_prompt': '旧污染'}}}
        values = {'subject_label':'语文','grade_label':'三年级','module':'上册','material_id':'fake',
                  'purpose':'practice','region':'北京市','duration_minutes':60,'total_score_x100':100,
                  'taught_scope':{'topics':['第一单元']}}
        with patch('services.workbench.guidance_submission.WorkbenchRepository') as repo, \
                patch('services.workbench.guidance_submission.GenerationWorkflowService.advance') as advance, \
                patch('services.workbench.guidance_submission.known_facts',return_value={}), \
                patch('services.workbench.guidance_submission.SpecService.get_spec',return_value={}), \
                patch('services.workbench.guidance_submission._resolve_material',return_value=('fake','教材')):
            repo.return_value.get.return_value=self.session
            with self.assertRaises(HTTPException) as raised:
                submit_guidance_values('test',1,values,True,True,'retry')
            self.assertEqual(raised.exception.status_code,422)
            self.assertIn('AI理解',raised.exception.detail)
            advance.assert_not_called()

    def test_real_user_text_is_not_filtered_by_its_wording(self):
        self.session['messages'].append({'id': 'human-later', 'role': 'user', 'text': '请补齐参考模板缺失题型'})
        repo = Mock()
        queue_completion(repo, self.session, 'guidance:new', {'changes': {}}, '确认生成')
        request = repo.admit_message.call_args.kwargs['template_completion']
        self.assertIn('请补齐参考模板缺失题型', request['requirements'])
