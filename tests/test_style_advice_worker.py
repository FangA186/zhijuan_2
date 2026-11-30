from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch
from services.draft_first.style_advice_worker import run_style_advice
from tests.test_draft_layout_worker import Jobs


class StyleAdviceWorkerTests(TestCase):
    def run_case(self,status,stop=False):
        job={'job_id':'advice','exam_id':'e','session_id':'s','version':1,'status':'QUEUED','attempts':[],'usage':{},'input':{'setup_id':'v1'}}
        jobs=Jobs(job);calls=[];finishes=[]
        payload={'summary':'建议','styles':{'mode':'exclusive','items':[{'style':'new_style','label':'证据推理','description':'根据材料推理','percent':50}]}}
        def run(*args):
            calls.append(1)
            if stop:jobs.job.update(status='CANCELLED',control_interrupt={'reason':'test'})
            if status=='exception':raise OSError('transport lost')
            return SimpleNamespace(status=status,payload=payload,usage={},error_code='test')
        drafts=SimpleNamespace(finish_style_advice=lambda *args,**kwargs:finishes.append((args,kwargs)))
        with patch('services.draft_first.style_advice_worker.DraftRepository',return_value=drafts):
            run_style_advice('advice',repository=jobs,runtime=SimpleNamespace(run=run))
        return calls,finishes
    def test_unknown_timeout_and_transport_are_not_replayed(self):
        for status in ['UNKNOWN','TIMED_OUT','exception']:
            calls,finished=self.run_case(status);self.assertEqual(len(calls),1);self.assertEqual(finished[0][0][1],'RECONCILING')
    def test_late_success_after_stop_never_publishes_suggestion(self):
        calls,finished=self.run_case('SUCCEEDED',True);self.assertEqual(len(calls),1);self.assertEqual(finished,[])
    def test_success_is_a_suggestion_only(self):
        _,finished=self.run_case('SUCCEEDED');self.assertEqual(finished[0][0][1],'COMPLETED');self.assertIn('suggestion',finished[0][1])
    def test_role_skill_and_provider_contract_are_registered(self):
        from services.draft_first.runtime import DraftRuntime
        from services.agent_runtime.dsh.prompt import build_instructions
        from tools.deepseek_json_contract import output_schema,declared_role
        job={'input':{},'active_request':{'role':'style_advisor','task_ref':'style:test','payload':{},'schema':'style-advice-v1','deadline':'2026-11-12T23:00:00Z'}}
        request=DraftRuntime()._request(job)
        self.assertEqual(request.role,'style_advisor');self.assertEqual(request.vision_inputs,())
        self.assertIn('styles',build_instructions(request,{}));self.assertEqual(len(request.skill_bundle_hash),64)
        schema=output_schema('style_advisor')
        self.assertNotIn('enum',schema['properties']['styles']['properties']['items']['items']['properties']['style'])
        self.assertEqual(declared_role({'messages':[{'role':'system','content':'Role: style_advisor.'}]}),'style_advisor')
