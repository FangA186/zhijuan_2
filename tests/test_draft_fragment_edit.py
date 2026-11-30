import unittest
from services.draft_first.document import apply_proposal
from tests.test_draft_render import content

class FragmentEditTests(unittest.TestCase):
    def proposal(self,op):return {'intent':'MODIFY','base_content_revision':1,'target_node_ids':['q1'],'operations':[op]}
    def test_exact_fragment_preserves_unselected_text(self):
        paper=content();paper['nodes'][1]['text']='说明首句。\n原有题目和选项内容。'
        op={'op':'replace_text','node_id':'q1','old_text':'说明首句。','text':'新说明首句。'}
        got=apply_proposal(paper,self.proposal(op))
        self.assertEqual(got['document']['nodes'][1]['text'],'新说明首句。\n原有题目和选项内容。')
    def test_ambiguous_missing_empty_and_unknown_fields_fail(self):
        paper=content();paper['nodes'][1]['text']='重复重复'
        for old in ['重复','不存在','']:
            with self.assertRaises(ValueError):apply_proposal(paper,self.proposal({'op':'replace_text','node_id':'q1','old_text':old,'text':'新'}))
        with self.assertRaises(ValueError):apply_proposal(paper,self.proposal({'op':'replace_text','node_id':'q1','new_text':'错误字段','text':'新'}))
    def test_whole_node_replacement_remains_supported(self):
        got=apply_proposal(content(),self.proposal({'op':'replace_text','node_id':'q1','text':'完整新题干'}))
        self.assertEqual(got['document']['nodes'][1]['text'],'完整新题干')
