"""Final material-group design owns semantic scope while leaf structure stays frozen."""
import copy
import unittest
from unittest.mock import Mock
from services.exam.generation_context import author_input
from services.exam.question_review import review_candidate


class AuthorGroupDesignTests(unittest.TestCase):
    def fixture(self):
        spec = {'stage': 'junior', 'subject_label': '语文', 'additional_prompt': '文言文对比，包含断句翻译'}
        slot = {'kind': 'material_group', 'material_group_id': 'g', 'section_id': 's',
            'section_title': '文言文阅读', 'section_order': 4, 'order': 16, 'template_slot_id': 'g',
            'knowledge_ids': ['咏雪', '陈太丘与友期行'], 'target_topic': '咏雪、陈太丘与友期行',
            'design_brief': '比较两篇人物言行，安排断句和文言句子翻译',
            'child_slots': [{'template_slot_id': 'q18', 'kind': 'short_answer', 'source_kind': 'translation',
                'score_x100': 200, 'target_topic': '峨眉山月歌', 'knowledge_ids': ['峨眉山月歌'],
                'material_group_id': 'g', 'order': 18}]}
        return spec, slot

    def test_author_receives_group_topics_without_mutating_frozen_plan(self):
        spec, slot = self.fixture()
        before = copy.deepcopy(slot)
        payload = author_input(spec, slot, 'q06')
        child = payload['slot']['child_slots'][0]
        self.assertEqual(child['knowledge_ids'], ['咏雪', '陈太丘与友期行'])
        self.assertEqual(child['target_topic'], slot['target_topic'])
        for key in ('template_slot_id', 'kind', 'source_kind', 'score_x100', 'material_group_id', 'order'):
            self.assertEqual(child[key], before['child_slots'][0][key])
        self.assertEqual(slot, before)
        self.assertEqual(payload['output_skeleton']['public']['children'][0]['score_x100'], 200)

    def test_group_policy_requires_comparison_and_no_public_punctuation_answer(self):
        payload = author_input(*self.fixture(), 'q06')
        policy = payload['material_group_policy']
        self.assertIn('design_brief', policy)
        self.assertIn('比较', policy)
        self.assertIn('public', policy)
        self.assertIn('标点', policy)
        self.assertIn('翻译', policy)

    def test_groups_without_final_design_keep_original_topics(self):
        spec, slot = self.fixture()
        del slot['design_brief']
        payload = author_input(spec, slot, 'q06')
        self.assertEqual(payload['slot']['child_slots'][0]['knowledge_ids'], ['峨眉山月歌'])

    def test_recall_fill_answers_are_not_supplied_elsewhere_in_group(self):
        payload = author_input(*self.fixture(), 'q06')
        policy = payload['material_group_policy']
        self.assertIn('识记或默写填空', policy)
        self.assertIn('同组共享材料或其他public题面', policy)
        self.assertIn('对应目标须挖空', policy)

    def test_reviewer_uses_same_group_scope_and_current_repair_revision(self):
        spec, slot = self.fixture()
        slot['question_revision_id'] = 'revision:repair:1'
        before = copy.deepcopy(slot)
        ctx = Mock(slot=slot, same_paper=[])
        ctx.spec = spec
        ctx.run.return_value = {'question_revision_id': slot['question_revision_id'],
            'action': 'manual_review', 'issues': [], 'summary': '待教师复核'}
        review_candidate(ctx, {}, {}, None)
        payload = ctx.run.call_args.args[1]
        self.assertEqual(payload['slot'], author_input(spec, slot, 'q06')['slot'])
        self.assertEqual(payload['question_revision_id'], 'revision:repair:1')
        self.assertEqual(slot, before)
