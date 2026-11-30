import unittest
from copy import deepcopy
from services.workbench.scope_prefill_contract import validate
from services.agent_runtime.contract import AgentRequest
from services.agent_runtime.dsh.prompt import build_content_blocks
from services.agent_runtime.dsh.scope import scoped_request
from services.agent_runtime.validation.final_payload import decode_final_payload
import json

CONTEXT={'sources':[{'id':'teacher','text':'1—8课；第4课除外'}],'images':[{'source_id':'image:a'}]}
VALUE={'status':'READY','scope_text':'第1—8课，第4课除外','requirements':[], 'questions':[],
       'source_coverage':[{'source_id':'teacher','status':'read'},{'source_id':'image:a','status':'read'}],
       'evidence':[{'source_id':'teacher','quote':'1—8课；第4课除外','description':'教师明确范围'}]}


class ScopeHintSourceIntegrityTests(unittest.TestCase):
    def test_structured_output_preserves_full_scope(self):
        self.assertEqual(validate(VALUE,CONTEXT)['scope_text'],VALUE['scope_text'])

    def test_missing_image_coverage_rejected(self):
        value=deepcopy(VALUE);value['source_coverage'].pop()
        with self.assertRaisesRegex(ValueError,'COVERAGE'):validate(value,CONTEXT)

    def test_unclear_source_and_invented_quote_rejected(self):
        value=deepcopy(VALUE);value['source_coverage'][1]['status']='unclear'
        with self.assertRaisesRegex(ValueError,'UNRESOLVED'):validate(value,CONTEXT)
        value=deepcopy(VALUE);value['evidence'][0]['quote']='整册'
        with self.assertRaisesRegex(ValueError,'QUOTE'):validate(value,CONTEXT)

    def test_review_cannot_prefill(self):
        value=deepcopy(VALUE);value.update(status='NEEDS_REVIEW',questions=['图片不清楚'])
        validate(value,CONTEXT)  # A time conflict need not erase a sourced scope.
        value['status']='NO_SCOPE'
        with self.assertRaisesRegex(ValueError,'PREFILL'):validate(value,CONTEXT)
        value['scope_text']='';validate(value,CONTEXT)

    def test_runtime_prompt_and_output_contract_agree(self):
        request=AgentRequest('t','deepseek-official','model','scope_prefill',CONTEXT,'scope-prefill-v1','','',1,'2099-01-01T00:00:00Z','isolated-requirements-no-tools')
        blocks=build_content_blocks(scoped_request(request,'model'),())
        self.assertIn('scope_text',json.dumps(blocks,ensure_ascii=False))
        output,error=decode_final_payload(request,{'output':json.dumps(VALUE)})
        self.assertIsNone(error);self.assertEqual(output,VALUE)
        _,error=decode_final_payload(request,{'output':'范围：第1—8课'})
        self.assertIsNotNone(error)
