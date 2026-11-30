"""Whole-part public metadata cannot be rebound as question prose or inferred from answers."""
import copy
from io import BytesIO
from zipfile import ZipFile
import unittest
from docx import Document
from services.workbench.native_prelude_facts import source_prelude_parts, atomic_masses
from services.workbench.native_prelude_context import compile_prelude_context, attach_trusted_prelude, prelude_identity
from services.workbench.native_prelude_public import public_prelude_context, public_atomic_masses
from services.reference_layout.native_manifest import compile_native_manifest, digest
from services.reference_layout.native_render import render_native_public
from tests.native_prelude_fixtures import fixture


class NativePreludeTests(unittest.TestCase):
    def test_source_proof_uses_real_parts_not_fixed_paragraph_numbers(self):
        source, structure, _ = fixture()
        proof = source_prelude_parts(source, structure)
        selectors = [item['selector'] for item in proof]
        self.assertEqual(selectors, ['context/academic_term', 'context/seat_label', 'context/title',
            'context/exam_metrics', 'context/atomic_masses', 'context/section/section/title'])
        document = Document(BytesIO(source))
        document.paragraphs[0].insert_paragraph_before('unmatched neutral prelude')
        output = BytesIO(); document.save(output)
        shifted = source_prelude_parts(output.getvalue(), structure)
        self.assertEqual([item['selector'] for item in shifted], selectors)
        self.assertNotEqual(shifted[0]['paragraph_id'], proof[0]['paragraph_id'])
        payload = {}
        attach_trusted_prelude(payload, source, structure)
        self.assertEqual(payload['trusted_context_parts'], proof)

    def test_full_binding_required_no_roles_images_or_unproved_new_context(self):
        source, structure, bindings = fixture()
        proof = compile_prelude_context(source, structure, bindings, required=True)
        for change in ('question', 'role', 'image', 'after-question'):
            changed = copy.deepcopy(bindings)
            roles = []
            if change == 'question': changed[0]['selectors'] = ['q1/prompt/99']
            if change == 'role': roles = [{'selector': 'context/academic_term', 'role': 'question_stem'}]
            if change == 'image': changed[-1]['images'] = {'rid': 'context/academic_term'}
            if change == 'after-question': changed[-1]['selectors'] = ['context/academic_term']
            with self.subTest(change=change), self.assertRaises(ValueError):
                compile_prelude_context(source, structure, changed, roles, required=True)
        self.assertEqual(len(proof['parts']), 6)
        with self.assertRaises(ValueError):
            compile_prelude_context(source, structure, bindings, required=False)

    def test_atomic_values_are_finite_unique_whitelisted_and_whole_input_only(self):
        value = atomic_masses('可能用到的相对原子质量：C-12 H-1 O-16Na-23')
        self.assertEqual(value, [{'element': 'C', 'mass': '12'}, {'element': 'H', 'mass': '1'},
            {'element': 'O', 'mass': '16'}, {'element': 'Na', 'mass': '23'}])
        for suffix in [' 答案是水', ' 姓名：某人', ' Xx-12', ' C-13', ' H-NaN', ' U-999']:
            self.assertIsNone(atomic_masses('可能用到的相对原子质量：C-12' + suffix))
        self.assertIsNone(atomic_masses('答案：C-12'))

    def test_fresh_public_render_has_blank_year_new_metrics_and_only_numeric_facts(self):
        source, structure, bindings = fixture()
        proof = compile_prelude_context(source, structure, bindings, required=True)
        record = {'prelude_context': proof}
        spec = {'title': '新标题', 'total_score_x100': 9000, 'duration_minutes': 45,
                'sections': [{'title': '新选择题'}]}
        context = public_prelude_context(record, spec, structure)
        self.assertEqual(context['context/academic_term'], '____-____学年度第_学期')
        self.assertEqual(context['context/exam_metrics'], '分值：90分 时间：45分钟')
        self.assertNotIn('2025', str(context))
        self.assertNotIn('原题干', str(context))
        self.assertEqual(len(public_atomic_masses(record)), 4)
        manifest = compile_native_manifest(source, structure, bindings)
        question = {'local_id': 'q1', 'kind': 'short_answer', 'score_x100': 10000, 'options': [],
            'children': [], 'material_ids': [], 'answer_space_lines': 0,
            'prompt': [{'type': 'text', 'text': '新题干'}, {'type': 'text', 'text': '新补充'}]}
        rendered = render_native_public(source, structure, manifest, [question], public_context=context)
        text = '\n'.join(p.text for p in Document(BytesIO(rendered)).paragraphs)
        self.assertIn('____-____学年度第_学期', text)
        self.assertIn('分值：90分 时间：45分钟', text)
        self.assertNotIn('2025', text); self.assertNotIn('源标题', text); self.assertNotIn('原题干', text)

    def test_freeze_recomputes_proof_and_rejects_mutation(self):
        source, structure, bindings = fixture()
        proof = compile_prelude_context(source, structure, bindings, required=True)
        record = {'prelude_context': proof, 'source_normalization': {'trusted': 'fixture'},
                  'manifest': {'entries': bindings}}
        self.assertEqual(prelude_identity(source, structure, record)['prelude_context_digest'], digest(proof))
        record['prelude_context']['parts'][0]['selector'] = 'context/seat_label'
        with self.assertRaises(ValueError): prelude_identity(source, structure, record)

    def test_static_textbox_mirror_has_no_independent_seat_metadata_atom(self):
        from tests.native_textbox_fixtures import textbox_source, mutate
        def change(root):
            for node in root.iter():
                if node.text == 'OLD_PRIVATE_LABEL': node.text = '座号：'
        source = mutate(textbox_source(holder_text=''), change)
        proof = source_prelude_parts(source, {'header': {}, 'sections': []})
        self.assertEqual([item['selector'] for item in proof], ['context/seat_label'])
