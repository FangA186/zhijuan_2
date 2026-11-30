"""Source-proven printed labels survive replacement without duplicated labels."""
from copy import deepcopy
from io import BytesIO
import unittest

from docx import Document

from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_printed_labels import preserve_question_label, question_label_map
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_selectors import render_selector
from tests.test_native_public_renderer import question, source


class NativePrintedLabelTests(unittest.TestCase):
    def test_single_and_composite_options_strip_only_matching_redundant_label(self):
        atoms = {'q1/option/A/0': 'A. 新甲', 'q1/option/B/0': 'B．新乙'}
        consume = lambda atom, kind: atoms[atom]
        self.assertEqual(render_selector('A．旧甲    B．旧乙', list(atoms), consume),
            'A．新甲    B．新乙')
        self.assertEqual(render_selector('A、旧甲', 'q1/option/A/0', consume), 'A、新甲')
        atoms['q1/option/A/0'] = 'B. 新内容'
        self.assertEqual(render_selector('A．旧甲', 'q1/option/A/0', consume), 'A．B. 新内容')
        self.assertEqual(render_selector('没有源标签', 'q1/option/A/0', consume), 'B. 新内容')
        for value in ('A字母开头', '“A.”是引用', '选出A.对应词语'):
            atoms['q1/option/A/0'] = value
            self.assertEqual(render_selector('A．旧甲', 'q1/option/A/0', consume), 'A．' + value)

    def test_question_number_comes_from_exact_structure_label_and_source_prefix(self):
        labels = {'q1': '1.'}
        for generated in ('新题面', '1. 新题面', '1、 新题面'):
            self.assertEqual(preserve_question_label(' 1．旧题面', 'q1/prompt/0', generated, labels),
                ' 1．新题面')
        for text in ('2026年旧题面', '1.2＋3', '2．旧题面', '没有题号'):
            self.assertEqual(preserve_question_label(text, 'q1/prompt/0', '新题面', labels), '新题面')
        self.assertEqual(preserve_question_label('1．旧题面', 'q1/prompt/1', '新段', labels), '新段')
        self.assertEqual(preserve_question_label('1．旧题面', 'q1/prompt/0', '2. 新题', labels), '1．2. 新题')
        self.assertEqual(preserve_question_label('1．旧题面', 'q1/prompt/0', '新题', {}), '新题')
        self.assertEqual(preserve_question_label('1．旧题面', 'q1/prompt/0', '1.2＋3', labels), '1．1.2＋3')

    def test_parent_subquestion_labels_and_arithmetic_stems(self):
        structure = {'sections': [{'questions': [{'id': 'parent', 'number_label': '12、',
            'children': [{'id': 'child', 'number_label': '(1)', 'children': []}]}]}]}
        labels = question_label_map(structure)
        self.assertEqual(preserve_question_label('12．旧材料', 'parent/prompt/0', '新材料', labels), '12．新材料')
        self.assertEqual(preserve_question_label('（1） 旧子题', 'child/prompt/0', '(1) 新子题', labels), '（1） 新子题')
        self.assertEqual(preserve_question_label('（1）旧子题', 'child/prompt/0', '1.2＋3＝____', labels),
            '（1）1.2＋3＝____')

    def test_real_docx_retains_number_and_option_style_with_generated_alias(self):
        raw = source('1．旧问题', 'A．旧甲    B．旧乙')
        structure = {'sections': [{'questions': [{'id': 'source-q1', 'number_label': '1', 'children': []}]}]}
        bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['source-q1/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'replace',
                'selectors': [['source-q1/option/A/0', 'source-q1/option/B/0']]}]
        public = deepcopy(question())
        public.update(local_id='generated-q01', kind='single_choice')
        public['options'] = [{'id': key, 'content': [{'type': 'text', 'text': key + '. 新' + key}]} for key in 'AB']
        manifest = compile_native_manifest(raw, structure, bindings)
        rendered = render_native_public(raw, structure, manifest, [public],
            question_aliases={'source-q1': 'generated-q01'})
        self.assertEqual([p.text for p in Document(BytesIO(rendered)).paragraphs],
            ['1．新的公开题面', 'A．新A    B．新B'])
