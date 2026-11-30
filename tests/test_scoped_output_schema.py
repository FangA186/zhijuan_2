import json
import unittest
import jsonschema
from tools.scoped_output_schema import schema_for_input, input_context
from tools.live_budget_responses import prepare_request, configured_model
from tests.test_native_proposal_strict_schema import structure_payload


class ScopedOutputTests(unittest.TestCase):
    def test_adapter_double_envelope_preserves_scope_in_real_run_body(self):
        from reference_code.adapter_contract import RunRequest
        from services.hermes_adapter.run_request import build_run_body
        context={'template_id':'t1','source_page_contract':{'allowed_pages':[1,2]},'teacher_instruction':'keep'}
        payload={'skill_name':'outer','skill_instructions':'outer instructions','input':{
            'skill_name':'inner','skill_instructions':'inner instructions','input':context}}
        request=RunRequest(task_ref='scope-test',provider='custom:totokens',model_id=configured_model(),
            role='template_structure_parser',input_payload=payload,schema_name='template_structure_v1',
            skill_bundle_hash='',policy_hash='',max_iterations=1,deadline_utc='2030-01-01T00:00:00Z',capability_grant_ref='test')
        body=build_run_body(request)
        self.assertIn('Output-Contract: scoped-v1',body['instructions'])
        self.assertEqual(json.loads(body['input']),context)
        self.assertEqual(input_context(body),context)
        # Hermes consumes model_options; the Responses transport carries these fields.
        wire=prepare_request({key:body[key] for key in ('model','instructions','input')})['text']['format']
        self.assertIn('scoped',wire['name'])
        self.assertEqual(wire['schema'],schema_for_input(request.role,payload))

    def body(self, role, context):
        return {'model': configured_model(), 'instructions': f'Role: {role}.\nRun-Ref: scope-test\nOutput-Contract: scoped-v1',
                'input': json.dumps(context)}

    def test_planner_phase_counts_and_ids_reach_actual_response_format(self):
        for context, target, empty, field in [
            ({'phase':'blueprint_design','expected_top_level_slot_ids':['slot1','slot2']}, 'slots','template_completion','slot_id'),
            ({'phase':'template_completion','fields_to_complete':[{'question_id':'q1'},{'question_id':'q2'}]}, 'template_completion','slots','question_id')]:
            context['output_schema']={'type':'null'}  # A supplied schema cannot replace the canonical one.
            wire=prepare_request(self.body('planner',context))['text']['format']['schema']
            self.assertEqual(wire,schema_for_input('planner',context))
            self.assertEqual(wire['type'],'object')
            self.assertEqual(wire['properties'][target]['minItems'],2)
            self.assertEqual(wire['properties'][target]['maxItems'],2)
            self.assertEqual(wire['properties'][empty]['maxItems'],0)
            validator=jsonschema.Draft202012Validator(wire['properties'][target]['items']['properties'][field])
            self.assertFalse(validator.is_valid('unexpected'))

    def test_source_page_scope_is_enforced_for_questions_and_groups(self):
        context={'template_id':'t1','source_page_contract':{'allowed_pages':[1,2]}}
        schema=prepare_request(self.body('template_structure_parser',context))['text']['format']['schema']
        validator=jsonschema.Draft202012Validator(schema)
        value=structure_payload(None)
        self.assertTrue(validator.is_valid(value))
        value['sections'][0]['questions'][0]['source_pages']=[3]
        self.assertFalse(validator.is_valid(value))
        value['sections'][0]['questions'][0]['source_pages']=[1]
        value['material_groups']=[{'id':'g','question_ids':['q1'],'source_pages':[3]}]
        self.assertFalse(validator.is_valid(value))

    def test_missing_ambiguous_or_invalid_context_is_not_silently_dropped(self):
        body=self.body('planner',{});body['input']='not JSON'
        with self.assertRaisesRegex(ValueError,'OUTPUT_SCOPE_MISSING'):prepare_request(body)
        context={'phase':'blueprint_design','expected_top_level_slot_ids':['x','x']}
        with self.assertRaisesRegex(ValueError,'IDENTITIES_INVALID'):prepare_request(self.body('planner',context))
        body=self.body('planner',{});text=json.dumps({'expected_top_level_slot_ids':['x']})
        body['input']=[{'role':'user','content':text},{'role':'user','content':text}]
        with self.assertRaisesRegex(ValueError,'AMBIGUOUS'):input_context(body)

    def test_multimodal_text_context_matches_plain_text_context(self):
        context={'source_page_contract':{'allowed_pages':[1]}}
        body={'input':[{'role':'user','content':[{'type':'input_text','text':json.dumps(context)},
            {'type':'input_text','text':'image label'},{'type':'input_image','image_url':'unused'}]}]}
        self.assertEqual(input_context(body),context)


if __name__=='__main__':unittest.main()
