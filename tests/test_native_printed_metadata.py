"""Frozen metadata and score restoration reject unproven or mismatched prose."""
import unittest
from services.reference_layout.native_public_metadata import restore_metadata
from services.reference_layout.native_score_labels import restore_score, question_scores


class PrintedMetadataTests(unittest.TestCase):
    def test_metrics_accepts_chinese_two_and_only_content_free_misbound_heading(self):
        structure={'sections':[{'questions':[{'number_label':'1—3'}]}, {'questions':[{'number_label':'4'}]}]}
        source='（全卷两个大题，共4个小题；满分100分，考试用时75分钟）'
        context={'context/total_score':'100','context/duration_minutes':'75'}
        self.assertEqual(restore_metadata(source,'阅读材料，完成第1—3题。',structure,context,
            selector='mg_1_3/prompt/0'),source)
        with self.assertRaisesRegex(ValueError,'BINDING_REPAIR_REQUIRED'):
            restore_metadata(source,'真实题干不能被当作元数据丢弃',structure,context,selector='q1/prompt/0')
        with self.assertRaisesRegex(ValueError,'FROZEN_MISMATCH'):
            restore_metadata(source,'',structure,dict(context,**{'context/total_score':'99'}),selector='context/metrics')

    def test_printed_score_must_match_public_and_existing_generated_scores(self):
        self.assertEqual(restore_score('31．原题（7分）','31．新题','q31',{'q31':700}),'31．新题 （7分）')
        with self.assertRaisesRegex(ValueError,'FROZEN_MISMATCH'):
            restore_score('原题（7分）','新题','q31',{'q31':600})
        with self.assertRaisesRegex(ValueError,'GENERATED_PRINTED_SCORE_MISMATCH'):
            restore_score('原题（7分）','新题（6分）','q31',{'q31':700})

    def test_composite_score_uses_children_not_first_leaf_heading_alias(self):
        questions=[{'local_id':'q35','children':[{'local_id':'q35.1','children':[],'score_x100':200},
            {'local_id':'q35.2','children':[],'score_x100':100}]}]
        structure={'sections':[{'questions':[{'id':'q32','score_x100':300,'children':[
            {'id':'q32_1','score_x100':200},{'id':'q32_2','score_x100':100}]}]}]}
        scores=question_scores(questions,{'q32':'q35.1','q32_1':'q35.1','q32_2':'q35.2'},structure)
        self.assertEqual(scores['q32'],300)
        self.assertEqual(scores['q32_1'],200)

    def test_source_section_instructions_are_whitelisted(self):
        structure={'sections':[{'id':'s1','title':'一、选择题','score_x100':6000}]}
        source='一、选择题（本大题共30小题，每小题2分，共60分。在每小题给出的四个选项中，只有一项符合题目要求。）'
        self.assertEqual(restore_metadata(source,'一、选择题',structure,{},selector='context/section/s1/title'),source)
        with self.assertRaisesRegex(ValueError,'SOURCE_UNPROVEN'):
            restore_metadata('一、选择题（正确答案为A）','一、选择题',structure,{},selector='context/section/s1/title')
