from copy import deepcopy
from unittest import TestCase
from services.draft_first.question_styles import normalize_styles, style_targets, validate_question_styles
from services.draft_first.paper_delivery import freeze_delivery, validate_combined_answers
from tests.test_draft_native_bridge import content


class QuestionStylePreferences(TestCase):
    def test_exclusive_percent_validation(self):
        for value in [{'mode':'overlap','items':[]}, {'items':[{'style':'scenario','percent':True}]},
                      {'items':[{'style':'scenario','percent':60},{'style':'inquiry','percent':50}]}]:
            with self.assertRaises(ValueError): normalize_styles(value)

    def test_largest_remainder_and_unrestricted_remainder(self):
        prefs={'mode':'exclusive','items':[{'style':'scenario','percent':30}]}
        self.assertEqual(style_targets(prefs,10),{'scenario':3})
        self.assertEqual(style_targets(prefs,7),{'scenario':2})
        self.assertEqual(style_targets({'items':[{'style':'scenario','percent':50},{'style':'inquiry','percent':50}]},3),{'scenario':2,'inquiry':1})

    def test_count_mismatch_not_silently_accepted(self):
        paper=content()
        with self.assertRaisesRegex(ValueError,'风格数量'):
            validate_question_styles(paper,{'items':[{'style':'scenario','percent':100}]})

    def test_only_this_session_template_can_be_selected(self):
        s={'state':{'answer_sheet_template':{'asset_id':'mine','sha256':'hash'}},'files':[]}
        with self.assertRaisesRegex(ValueError,'已变化'):
            freeze_delivery(s,{'paper_delivery':{'mode':'separate','answer_template_id':'other'}},{})
        out=freeze_delivery(s,{'paper_delivery':{'mode':'separate','answer_template_id':'mine'}},{})
        out['answer_template']['sha256']='changed'
        self.assertEqual(s['state']['answer_sheet_template']['sha256'],'hash')

    def test_combined_requires_matching_current_reference(self):
        s={'state':{},'files':[{'id':'ref','kind':'original','source_purpose':'template','template_id':'t','status':'READY'}]}
        with self.assertRaisesRegex(ValueError,'题卡合一需要'):
            freeze_delivery(s,{'paper_delivery':{'mode':'combined','combined_reference_id':'ref'}},{'template_id':'changed'})
        self.assertEqual(freeze_delivery(s,{'paper_delivery':{'mode':'combined','combined_reference_id':'ref'}},{'template_id':'t'})['mode'],'combined')

    def test_combined_edit_cannot_remove_all_answer_areas(self):
        from tests.test_draft_native_bridge import content
        paper=content()
        paper['nodes']=[n for n in paper['nodes'] if n['kind'] not in {'answer_space','option'}]
        with self.assertRaisesRegex(ValueError,'缺少可作答位置'):
            validate_combined_answers(paper,{'paper_delivery':{'mode':'combined'}})
