from unittest import TestCase
from services.draft_first.question_styles import normalize_styles,style_targets
from services.draft_first.setup_state import generation_values,setup_epoch
from services.workbench.repository import WorkbenchConflict
from services.draft_first.legacy_guard import assert_legacy_generation


class SixStepSetup(TestCase):
    def session(self):
        s={'state':{},'files':[],'messages':[]}
        s['state']['draft_setup']={'setup_id':'setup','source_epoch':setup_epoch(s),'values':{'title':'saved'},
                                  'style_decision':'unrestricted','accepted_styles':{'mode':'exclusive','items':[]},'advice':None}
        return s
    def test_custom_styles_are_validated_and_counted(self):
        styles=normalize_styles({'mode':'exclusive','items':[{'style':'material_analysis','label':'材料分析','description':'结合证据分析','percent':60},{'style':'direct','label':'直接设问','description':'保留基础考查','percent':40}]})
        self.assertEqual(style_targets(styles,10),{'material_analysis':6,'direct':4})
        for item in [{'style':'ordinary','label':'任意','percent':30},{'style':'bad:tag','label':'异常','percent':30},{'style':'custom','percent':30}]:
            with self.assertRaises(ValueError):normalize_styles({'items':[item]})
    def test_pending_advice_does_not_enter_generation(self):
        s=self.session();s['state']['draft_setup']['style_decision']='pending'
        with self.assertRaisesRegex(ValueError,'采用'):generation_values(s,'setup')
    def test_saved_values_and_adopted_styles_are_the_only_generation_input(self):
        s=self.session();setup=s['state']['draft_setup'];setup['style_decision']='adopted';setup['accepted_styles']={'mode':'exclusive','items':[{'style':'custom','label':'自定义','percent':50}]}
        values=generation_values(s,'setup');self.assertEqual(values['title'],'saved');self.assertEqual(values['question_styles']['items'][0]['percent'],50)
        values['question_styles']['items'][0]['percent']=100;self.assertEqual(setup['accepted_styles']['items'][0]['percent'],50)
    def test_changed_sources_and_wrong_setup_version_are_blocked(self):
        s=self.session()
        with self.assertRaises(WorkbenchConflict):generation_values(s,'other')
        s['messages'].append({'id':'draft-requirements:new','role':'user','text':'changed'})
        with self.assertRaises(WorkbenchConflict):generation_values(s,'setup')
    def test_legacy_generation_guard_preserves_legacy_mode(self):
        assert_legacy_generation({'state':{}})
        with self.assertRaisesRegex(ValueError,'AI出题'):assert_legacy_generation({'state':{'workflow_mode':'draft_first_v1'}})

    def test_old_command_generation_is_rejected_in_draft_mode(self):
        from services.workbench.commands import execute
        for operation in ['generate','plan','confirm_plan','advance_workflow']:
            result=execute(operation,{},'开始出题',{'exam_id':'current','state':{'workflow_mode':'draft_first_v1'}},'test')
            self.assertEqual(result[0],'REJECTED')
