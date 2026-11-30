"""Tab-separated atomic facts are proven as a whole and retain source part positions."""
from io import BytesIO
import unittest
from docx import Document
from services.workbench.native_prelude_facts import source_prelude_parts
from services.workbench.native_prelude_context import compile_prelude_context
from services.workbench.native_prelude_public import public_atomic_masses, public_prelude_context
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_render import render_native_public


def source(tail='Na-23'):
    document = Document()
    document.add_paragraph('可能用到的相对原子质量：C-12 H-1 O-16\t\t' + tail)
    document.add_paragraph('1．原题干')
    out = BytesIO(); document.save(out)
    return out.getvalue()


class NativeAtomicPartTests(unittest.TestCase):
    def test_whole_paragraph_proof_keeps_full_list_across_empty_tab_part(self):
        raw = source()
        structure = {'version': 1, 'header': {}, 'sections': []}
        proof = source_prelude_parts(raw, structure)
        self.assertEqual([p['part_index'] for p in proof], [0, 2])
        self.assertEqual([p['selector'] for p in proof],
            ['context/atomic_masses', 'context/atomic_masses/part/2'])
        self.assertTrue(proof[0]['is_header']); self.assertFalse(proof[1]['is_header'])
        record = {'prelude_context': {'parts': proof}}
        self.assertEqual([r['element'] for r in public_atomic_masses(record)], ['C', 'H', 'O', 'Na'])
        context = public_prelude_context(record, {}, structure)
        self.assertEqual(context['context/atomic_masses'], '可能用到的相对原子质量：C-12 H-1 O-16')
        self.assertEqual(context['context/atomic_masses/part/2'], 'Na-23')
        bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace',
            'selectors': ['context/atomic_masses', None, 'context/atomic_masses/part/2'], 'images': {}},
            {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': ['q1/prompt/0'], 'images': {}}]
        compile_prelude_context(raw, structure, bindings, required=True)
        manifest = compile_native_manifest(raw, structure, bindings)
        question = {'local_id': 'q1', 'kind': 'short_answer', 'score_x100': 100, 'options': [],
            'children': [], 'material_ids': [], 'answer_space_lines': 0,
            'prompt': [{'type': 'text', 'text': '新题干'}]}
        data = render_native_public(raw, structure, manifest, [question], public_context=context)
        rendered = Document(BytesIO(data)).paragraphs[0].text
        self.assertIn('O-16\t\tNa-23', rendered)

    def test_duplicate_or_private_suffix_cannot_hide_in_later_part(self):
        for tail in ['C-12', 'Na-23 答案是水', 'Na-23 姓名：某人']:
            with self.assertRaises(ValueError):
                source_prelude_parts(source(tail), {'header': {}, 'sections': []})

    def test_dynamic_selector_on_wrong_part_or_as_image_is_rejected(self):
        raw = source(); structure = {'header': {}, 'sections': []}
        for part in [1, 999]:
            bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace',
                'selectors': ['context/atomic_masses', None, 'context/atomic_masses/part/' + str(part)],
                'images': {}}]
            with self.assertRaises(ValueError):
                compile_prelude_context(raw, structure, bindings, required=True)
