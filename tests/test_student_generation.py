"""Offline student-only routing, privacy, repair and evidence boundaries."""
import copy
import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import patch

from reference_code.adapter_contract import RunResult
from services.exam.generation_context import GenerationContext, GenerationFailure
from services.exam.student_generation import generate_student
from services.exam.student_generation_checks import validate_student
from services.hermes_adapter.schema_validator import validate_student_candidate
from tools.deepseek_json_contract import output_schema
from services.hermes_adapter.final_payload import decode_final_payload


PUBLIC = {'local_id': 'q01', 'kind': 'fill_blank', 'prompt': [{'type': 'text', 'text': '计算：2＋3＝____。'}],
          'options': [], 'score_x100': 200, 'material_ids': [], 'children': [], 'answer_space_lines': 1}
SPEC = {'stage': 'primary', 'subject_label': '数学',
        'taught_scope': {'topics': ['加法'], 'excluded_topics': [], 'scope_confirmed': True}}
SLOT = {'kind': 'fill_blank', 'score_x100': 200, 'target_topic': '加法',
        'question_revision_id': 'rev1', 'spec_revision': 1, 'plan_revision': 1}


class Adapter:
    def __init__(self, values):
        self.values, self.calls = values, []
    def run_stage(self, request, emit, cancelled):
        self.calls.append(request)
        value = self.values.pop(0)
        return value if isinstance(value, RunResult) else RunResult('SUCCEEDED', value, (), {'total_tokens': 17}, None)


class StudentGenerationTests(unittest.TestCase):
    def context(self, values, cancelled=lambda: False):
        adapter, events = Adapter(values), []
        ctx = GenerationContext(adapter, copy.deepcopy(SPEC), copy.deepcopy(SLOT), 'q01', 'exam',
                                None, events.append, cancelled)
        ctx.same_paper = []
        return ctx, adapter, events

    def test_public_only_contract_rejects_private_and_nested_answers(self):
        validate_student_candidate({'public': PUBLIC})
        for candidate in ({'public': PUBLIC, 'private': {'answers': []}},
                          {'public': {**PUBLIC, 'correct_option_ids': []}}):
            with self.assertRaises(ValueError):
                validate_student_candidate(candidate)
        schema = output_schema('student_author')
        self.assertEqual(set(schema['properties']), {'public'})
        self.assertNotIn('Answer', schema.get('$defs', {}))

    def test_real_context_routes_one_student_role_and_no_answer_contract(self):
        ctx, adapter, events = self.context([{'public': PUBLIC}])
        result = generate_student(ctx, (), (), None)
        self.assertEqual([r.role for r in adapter.calls], ['student_author'])
        request = adapter.calls[0]
        self.assertEqual(request.schema_name, 'student_candidate')
        payload = json.dumps(request.input_payload)
        self.assertNotIn('private', payload)
        self.assertNotIn('answers', payload)
        self.assertEqual(set(result['candidate']), {'public'})
        self.assertEqual(result['validation']['overall_status'], 'REVIEW')
        self.assertEqual(result['validation']['answer_verification'], 'NOT_RUN')
        self.assertEqual(list(result['usage'].values()), [{'total_tokens': 17}])
        self.assertTrue(any(e['event'] == 'candidate_checkpoint' for e in events))
        with self.assertRaisesRegex(GenerationFailure, 'ROLE_FORBIDDEN'):
            ctx.run('solver', {}, 'blind_solver')
        self.assertEqual(len(adapter.calls), 1)

    def test_repair_is_bounded_and_failed_scores_never_returned(self):
        wrong = {'public': {**PUBLIC, 'score_x100': 300}}
        ctx, adapter, events = self.context([wrong, wrong, wrong])
        with self.assertRaisesRegex(GenerationFailure, 'REPAIR_EXHAUSTED'):
            generate_student(ctx, (), (), None)
        self.assertEqual(len(adapter.calls), 3)
        self.assertEqual(sum(e['event'] == 'repair_reserved' for e in events), 2)
        self.assertEqual(adapter.calls[-1].input_payload['slot']['question_revision_id'], 'rev1:repair:2')

    def test_unknown_is_never_retried_and_cancel_makes_no_call(self):
        ctx, adapter, _ = self.context([RunResult('UNKNOWN', None, (), {}, 'EXTERNAL_UNKNOWN')])
        with self.assertRaises(GenerationFailure) as caught:
            generate_student(ctx, (), (), None)
        self.assertEqual(caught.exception.status, 'UNKNOWN')
        self.assertEqual(len(adapter.calls), 1)
        ctx, adapter, _ = self.context([], lambda: True)
        with self.assertRaises(GenerationFailure) as caught:
            generate_student(ctx, (), (), None)
        self.assertEqual(caught.exception.status, 'CANCELLED')
        self.assertFalse(adapter.calls)

    def test_private_rejected_output_is_not_fed_into_repairs(self):
        bad = {'public': PUBLIC, 'private': {'answers': ['secret-reference-answer']}}
        ctx, adapter, _ = self.context([RunResult('FAILED', bad, (), {}, 'HERMES_OUTPUT_INVALID:private'), {'public': PUBLIC}])
        result = generate_student(ctx, (), (), None)
        self.assertNotIn('secret-reference-answer', json.dumps(adapter.calls[-1].input_payload))
        self.assertNotIn('private', result['candidate'])

    def test_private_revision_context_is_rejected_before_call(self):
        ctx, adapter, _ = self.context([])
        with self.assertRaisesRegex(GenerationFailure, 'PRIVATE_CONTEXT_FORBIDDEN'):
            generate_student(ctx, (), (), {'previous_candidate': {'private': {'answers': ['secret']}}})
        self.assertFalse(adapter.calls)

    def test_nested_material_schema_and_unknown_keys_rejected(self):
        child = {**PUBLIC, 'local_id': 'q01.1'}
        group = {**PUBLIC, 'kind': 'material_group', 'score_x100': 0, 'children': [child]}
        validate_student_candidate({'public': group})
        with self.assertRaises(ValueError):
            validate_student_candidate({'public': {**group, 'children': [{**child, 'answer': '5'}]}})

    def test_version_bound_checks_and_slot_identity(self):
        record = validate_student({'public': PUBLIC}, SLOT, SPEC, 'q01')
        changed = validate_student({'public': PUBLIC}, {**SLOT, 'question_revision_id': 'rev2'}, SPEC, 'q01')
        self.assertNotEqual(record['content_hash'], changed['content_hash'])
        bad = validate_student({'public': {**PUBLIC, 'local_id': 'wrong'}}, SLOT, SPEC, 'q01')
        self.assertEqual(bad['overall_status'], 'FAIL')
        self.assertEqual({c['status'] for c in record['rule_checks'] if c['rule_id'] in
                          {'ANSWER_AND_RUBRIC', 'BLIND_COMPARISON', 'REVIEWER'}}, {'REVIEW'})
        self.assertEqual({c['execution_status'] for c in record['rule_checks'] if c['rule_id'] in
                          {'ANSWER_AND_RUBRIC', 'BLIND_COMPARISON', 'REVIEWER'}}, {'NOT_RUN'})

    def test_public_pinyin_flows_from_student_author_into_trusted_png(self):
        diagram = {'type': 'diagram', 'spec': {'kind': 'pinyin', 'syllables': ['xué', 'xí'], 'blank_count': 2}}
        ctx, adapter, _ = self.context([{'public': {**PUBLIC, 'prompt': [diagram]}}])
        with tempfile.TemporaryDirectory() as directory, patch('services.diagram_assets.ASSET_DIR', Path(directory)):
            result = generate_student(ctx, (), (), None)
            asset = result['candidate']['public']['prompt'][0]
            from services.diagram_assets import load_native_diagram_png
            self.assertEqual(asset['type'], 'asset')
            self.assertTrue(load_native_diagram_png(asset['asset_id'], asset['alt']).startswith(b'\x89PNG'))
            self.assertNotIn('学习', asset['alt'])
            self.assertEqual(result['validation']['overall_status'], 'REVIEW')
            check = next(c for c in result['validation']['rule_checks'] if c['rule_id'] == 'ASSET_INTEGRITY')
            self.assertEqual(check['status'], 'PASS')
            self.assertNotIn('private', result['candidate'])

    def test_http_final_payload_enforces_new_role_schema(self):
        ctx, adapter, _ = self.context([{'public': PUBLIC}])
        generate_student(ctx, (), (), None)
        request = adapter.calls[0]
        _, error = decode_final_payload(request, {'output': json.dumps({'public': PUBLIC, 'private': {}})})
        self.assertTrue(error.startswith('HERMES_OUTPUT_INVALID'))
        payload, error = decode_final_payload(request, {'output': json.dumps({'public': PUBLIC})})
        self.assertIsNone(error)
        self.assertEqual(payload, {'public': PUBLIC})


if __name__ == '__main__':
    unittest.main()
