"""Student author input privacy and combined trusted diagrams, offline."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from services.exam.student_generation import generate_student
from services.diagram_assets import load_native_diagram_png
from tests import test_student_generation as fixtures
PUBLIC = fixtures.PUBLIC


class StudentInputPrivacyTests(unittest.TestCase):
    def test_source_and_private_context_are_never_sent_to_student_author(self):
        ctx, adapter, _ = fixtures.StudentGenerationTests().context([{'public': PUBLIC}])
        ctx.spec.update(confirmed_template={'raw_text': 'SOURCE_SECRET', 'answers': ['ANSWER_SECRET']},
            native_source={'body': 'NATIVE_SECRET'}, english_constraints={'pages': [{'ocr': 'OCR_SECRET'}],
            'allowed_vocabulary': ['hello']},
            provided_materials=[{'id': 'm1', 'title': '材料', 'text': 'TEACHER_APPROVED', 'rights_confirmed': True},
                                {'id': 'm2', 'text': 'UNAPPROVED_SECRET', 'rights_confirmed': False}])
        ctx.slot.update(source_text='SLOT_SECRET', native_manifest={'original': 'MANIFEST_SECRET'},
                        private={'answers': ['PRIVATE_SECRET']})
        generate_student(ctx, (), (), None)
        payload = json.dumps(adapter.calls[0].input_payload, ensure_ascii=False)
        for secret in ('SOURCE_SECRET', 'ANSWER_SECRET', 'NATIVE_SECRET', 'OCR_SECRET',
                       'UNAPPROVED_SECRET', 'SLOT_SECRET', 'MANIFEST_SECRET', 'PRIVATE_SECRET'):
            self.assertNotIn(secret, payload)
        self.assertIn('TEACHER_APPROVED', payload)
        self.assertIn('hello', payload)

    def test_three_typed_diagrams_materialize_without_any_private_data(self):
        specs = [{'kind': 'pinyin', 'syllables': ['xué', 'xí'], 'blank_count': 2},
                 {'kind': 'mind_map', 'nodes': [{'id': 'a', 'text': '植物', 'blank': False},
                    {'id': 'b', 'text': '', 'blank': True}], 'edges': [{'from': 'a', 'to': 'b'}]},
                 {'kind': 'dialogue', 'left': '你喜欢什么运动？', 'right': '我喜欢跑步。'}]
        candidate = {'public': {**PUBLIC, 'prompt': [{'type': 'diagram', 'spec': spec} for spec in specs]}}
        ctx, adapter, _ = fixtures.StudentGenerationTests().context([candidate])
        with tempfile.TemporaryDirectory() as directory, patch('services.diagram_assets.ASSET_DIR', Path(directory)):
            result = generate_student(ctx, (), (), None)
            self.assertEqual(set(result['candidate']), {'public'})
            blocks = result['candidate']['public']['prompt']
            self.assertEqual(len(blocks), 3)
            self.assertTrue(all(b['type'] == 'asset' for b in blocks))
            for block in blocks:
                self.assertTrue(load_native_diagram_png(block['asset_id'], block['alt']).startswith(b'\x89PNG'))
            check = next(c for c in result['validation']['rule_checks'] if c['rule_id'] == 'ASSET_INTEGRITY')
            self.assertEqual(check['status'], 'PASS')
            self.assertEqual(result['validation']['overall_status'], 'REVIEW')
            self.assertEqual(len(adapter.calls), 1)

    def test_native_component_requirements_drop_source_and_reject_unknown_paths(self):
        from services.exam.student_generation_input import author_slot
        item = {'component_path': 'prompt/0/cell/1/2', 'type': 'text', 'source_container': 'inline',
                'capacity_policy': 'preserve_container_no_truncation', 'source_text': 'SECRET',
                'private': {'answers': ['SECRET']}}
        clean = author_slot({'native_content_requirements': [item]})
        self.assertNotIn('SECRET', json.dumps(clean))
        self.assertEqual(clean['native_content_requirements'][0]['component_path'], 'prompt/0/cell/1/2')
        with self.assertRaises(ValueError):
            author_slot({'native_content_requirements': [{**item, 'component_path': '../../source'}]})

    def test_native_component_shape_is_checked_after_materialization(self):
        from services.exam.student_generation_checks import validate_student
        from tests.test_student_generation import SLOT, SPEC
        requirement = {'component_path': 'prompt/0', 'type': 'asset', 'source_container': 'inline',
                       'capacity_policy': 'preserve_container_no_truncation',
                       'diagram_kind': 'pinyin', 'diagram_shape': {'syllable_count': 2, 'blank_count': 2}}
        record = validate_student({'public': PUBLIC}, {**SLOT, 'native_content_requirements': [requirement]}, SPEC, 'q01')
        self.assertEqual(record['overall_status'], 'FAIL')
        self.assertEqual(next(c['status'] for c in record['rule_checks']
                              if c['rule_id'] == 'NATIVE_COMPONENT_SHAPE'), 'FAIL')

    def test_native_skeleton_allocates_blocks_options_and_tables(self):
        from services.exam.student_generation_skeleton import apply_shape
        requirements = [{'component_path': path, 'type': kind, 'source_container': 'inline',
                         'capacity_policy': 'preserve_container_no_truncation'} for path, kind in
                        [('prompt/0', 'text'), ('prompt/1', 'asset'),
                         ('prompt/2/header/1', 'text'), ('prompt/2/cell/1/1', 'text'),
                         ('option/A/0', 'text'), ('option/B/0', 'text')]]
        requirements[1].update(diagram_kind='pinyin', diagram_shape={'syllable_count': 2, 'blank_count': 2})
        import copy
        public = apply_shape(copy.deepcopy(PUBLIC), {'native_content_requirements': requirements})
        self.assertEqual([b['type'] for b in public['prompt']], ['text', 'diagram', 'table'])
        self.assertEqual([o['id'] for o in public['options']], ['A', 'B'])
        self.assertEqual(len(public['prompt'][2]['rows']), 2)
        self.assertEqual(len(public['prompt'][2]['headers']), 2)

    def test_author_supplied_asset_fails_instead_of_becoming_trusted(self):
        candidate = {'public': {**PUBLIC, 'prompt': [{'type': 'asset', 'asset_id': 'a' * 64, 'alt': '伪造'}]}}
        ctx, adapter, _ = fixtures.StudentGenerationTests().context([candidate] * 3)
        from services.exam.generation_context import GenerationFailure
        with self.assertRaisesRegex(GenerationFailure, 'REPAIR_EXHAUSTED'):
            generate_student(ctx, (), (), None)
        self.assertEqual(len(adapter.calls), 3)


if __name__ == '__main__':
    unittest.main()
