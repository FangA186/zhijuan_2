"""Build and validate the actual dsh request locally without starting a subprocess."""
import json
from unittest import TestCase
from unittest.mock import Mock

from jsonschema import Draft202012Validator
from services.agent_runtime.dsh.prompt import build_content_blocks
from services.agent_runtime.dsh.scope import scoped_request
from services.agent_runtime.validation.final_payload import decode_final_payload
from services.agent_runtime.validation.schema_validator import load_schema
from services.draft_first.difficulty_plan import review_input
from services.draft_first.reference_policy import prepare_reference_contract
from services.draft_first.runtime import DraftRuntime, next_request
from services.draft_first.worker import _checked_payload, _role_payload, run_draft_job
from tests.draft_fixture import node, paper_document
from tests.test_draft_generation_difficulty import generation_job, classified
from tools.deepseek_json_contract import output_schema, strict_schema
from tools.scoped_output_schema import difficulty_review_schema


class DraftDifficultyRuntimeTests(TestCase):
    def build_request(self, payload):
        job = generation_job()
        job['active_request'] = next_request(job, 'paper_reviewer', payload)
        adapter = Mock()
        runtime = DraftRuntime(adapter=adapter)
        runtime.run(job, None, None, lambda _: None, lambda: False)
        request = adapter.run_stage.call_args.args[0]
        scoped = scoped_request(request, 'deepseek-flash', 'offline-test')
        prompt = build_content_blocks(scoped)[0]['text']
        self.assertIn('Role: paper_reviewer.', prompt)
        self.assertIn(f'Run-Ref: {request.task_ref}', prompt)
        self.assertIn('Do not call any tools', prompt)
        self.assertEqual(request.material_paths, ())
        self.assertEqual(request.vision_inputs, ())
        return request, prompt

    def test_dsh_difficulty_review_uses_strict_scope_and_decoder(self):
        payload = {'phase': 'difficulty_classification', 'top_level_question_ids': ['q1', 'q2']}
        request, prompt = self.build_request(payload)
        self.assertEqual(request.schema_name, 'draft-difficulty-review-v1')
        self.assertIn('"enum": ["q1", "q2"]', prompt)
        self.assertIn('"difficulty_assessments"', prompt)
        canonical = load_schema('draft-difficulty-review-v1.schema.json')
        wire = strict_schema(difficulty_review_schema(canonical, payload))
        Draft202012Validator.check_schema(wire)
        validator = Draft202012Validator(wire)
        self.assertEqual(wire['properties']['difficulty_assessments']['type'], 'array')
        valid = classified(('basic', 'advanced'))
        self.assertTrue(validator.is_valid(valid))
        self.assertEqual(decode_final_payload(request, {'output': json.dumps(valid)}), (valid, None))
        valid['difficulty_assessments'][0]['node_id'] = 'forged'
        self.assertFalse(validator.is_valid(valid))
        self.assertIsNotNone(decode_final_payload(request, {'output': json.dumps(valid)})[1])

    def test_ordinary_paper_review_schema_does_not_change(self):
        request, prompt = self.build_request({'phase': 'review', 'allowed_review_node_ids': ['q1']})
        self.assertEqual(request.schema_name, 'paper-review-v1')
        strict = output_schema('paper_reviewer')
        self.assertEqual(set(strict['required']), {'status', 'issues'})
        valid = {'status': 'PASS', 'issues': []}
        self.assertTrue(Draft202012Validator(strict).is_valid(valid))
        self.assertEqual(decode_final_payload(request, {'output': json.dumps(valid)}), (valid, None))
        self.assertNotIn('"difficulty_assessments"', prompt)

    def test_declared_slots_preserve_synthetic_question_identity(self):
        job = generation_job()
        frozen = job['input']
        structure = {'sections': [{'id': 's', 'title': '共2小题', 'questions': [
            {'id': 'a', 'kind': 'single_choice', 'number_label': '1'},
            {'id': 'b', 'kind': None, 'number_label': '2'},
        ]}]}
        frozen['structure'] = structure
        frozen['spec']['content_outline'] = {
            'reference_contract': prepare_reference_contract(structure, 'declared_slots'),
        }
        plan = _role_payload(job)[1]['difficulty_plan']
        self.assertEqual([s['reference_question_refs'] for s in plan['slots']],
                         [['reference-question:a'], ['planned-question:b']])
        paper = paper_document()
        paper['nodes'] = [dict(node('section', 'section', None, 0), source_refs=['reference-section:s'])]
        for index, ref in enumerate(('reference-question:a', 'planned-question:b'), 1):
            qid = f'q{index}'
            paper['nodes'].append(dict(node(qid, 'question', 'section', index, '哪项正确？'),
                                       number_label=str(index), source_refs=[ref]))
            paper['nodes'].extend([node(qid + 'a', 'option', qid, 0, 'A. 甲'),
                                   node(qid + 'b', 'option', qid, 1, 'B. 乙')])
        checked = _checked_payload(job, {'paper': paper, 'scoring_intent': {'deferred_issues': []}})
        self.assertEqual(review_input(job, checked['paper'], plan)['top_level_question_ids'], ['q1', 'q2'])

    def test_requeued_interrupted_review_never_dispatches_again(self):
        for status in ('RUNNING', 'RECONCILING'):
            with self.subTest(status=status):
                job = generation_job()
                job.update(status=status, difficulty_review_input={'phase': 'difficulty_classification'})
                repository, runtime = Mock(), Mock()
                repository.get_by_job_id.return_value = job
                run_draft_job(job['job_id'], repository=repository, runtime=runtime)
                runtime.run.assert_not_called()
                repository.replace.assert_not_called()
