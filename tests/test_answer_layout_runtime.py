from hashlib import sha256
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from services.draft_first.answer_template_render import ensure_answer_binding, AnswerTemplateUnknown
from services.draft_first.runtime import DraftRuntime
from services.agent_runtime.dsh.prompt import build_instructions
from tools.deepseek_json_contract import output_schema
from tests.test_draft_layout_worker import Jobs
from tests.test_draft_template_render import inputs


class AnswerLayoutRuntime(TestCase):
    def test_unknown_and_transport_exception_never_repeat(self):
        raw,paper,_=inputs()
        for response in ['UNKNOWN','TIMED_OUT','exception']:
            jobs=Jobs({'job_id':'job','session_id':'s','version':1,'status':'RUNNING','attempts':[],
                       'input':{'kinds':['answer_sheet_pdf'],'spec':{'paper_delivery':{'answer_template':{'storage_key':'source','sha256':sha256(raw).hexdigest()}}},'content':paper}})
            calls=[]
            def run(*args):
                calls.append(1)
                if response=='exception':raise OSError('connection lost')
                return SimpleNamespace(status=response,payload=None,usage={},error_code=None)
            with self.assertRaises(AnswerTemplateUnknown):
                ensure_answer_binding(jobs.job,jobs,SimpleNamespace(run=run),SimpleNamespace(read=lambda _:raw))
            self.assertEqual(len(calls),1)
            self.assertTrue(jobs.job['active_request']['task_ref'])

    def test_visual_role_uses_schema_skill_and_frozen_images(self):
        job={'input':{'spec':{'paper_delivery':{'answer_template':{'visual':{'pages':[{'asset_id':'p1'}]}}}}},
             'active_request':{'role':'answer_layout_reader','task_ref':'x','payload':{},'schema':'answer-template-visual-v1','deadline':'2026-11-12T20:00:00Z'}}
        with patch('services.requirements.vision.payloads',return_value=({'paragraph_id':'p1'},)) as images:
            request=DraftRuntime()._request(job)
        self.assertEqual(request.role,'answer_layout_reader');self.assertEqual(len(request.vision_inputs),1)
        self.assertIn('source_sha256',build_instructions(request,{}))
        self.assertIn('section_styles',output_schema('answer_layout_reader')['properties'])
        from tools.deepseek_json_contract import declared_role
        self.assertEqual(declared_role({'messages':[{'role':'system','content':'Role: answer_layout_reader.'}]}),'answer_layout_reader')
        images.assert_called_once_with([{'asset_id':'p1'}])

    def test_late_success_after_stop_does_not_save_binding(self):
        raw,paper,_=inputs()
        jobs=Jobs({'job_id':'job','session_id':'s','version':1,'status':'RUNNING','attempts':[],
                   'input':{'kinds':['answer_sheet_pdf'],'spec':{'paper_delivery':{'answer_template':{'storage_key':'source','sha256':sha256(raw).hexdigest()}}},'content':paper}})
        def run(*args):
            jobs.job.update(status='CANCELLED',control_interrupt={'reason':'user stop'})
            return SimpleNamespace(status='SUCCEEDED',payload={},usage={},error_code=None)
        with self.assertRaises(AnswerTemplateUnknown):
            ensure_answer_binding(jobs.job,jobs,SimpleNamespace(run=run),SimpleNamespace(read=lambda _:raw))
        self.assertEqual(jobs.job['status'],'CANCELLED');self.assertNotIn('answer_card_binding',jobs.job)
