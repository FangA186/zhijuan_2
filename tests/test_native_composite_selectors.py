"""Offline finite composite bindings, including the authorized original Word."""
import copy
import json
from pathlib import Path
import unittest
from io import BytesIO

import jsonschema
from docx import Document
from lxml import etree as ET

from services.reference_layout.native_manifest import compile_native_manifest, source_tree
from services.reference_layout.native_model import NS, parts
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_selectors import (flatten_selectors,
    source_option_layout, validate_source_selector)
from services.workbench.native_requirements import content_requirements
from tests.test_native_public_renderer import question, source


class CompositeTests(unittest.TestCase):
    def fixture(self):
        raw = source('题面', 'A．旧甲    B．旧乙', 'C．旧丙')
        bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']},
            {'paragraph_id': 'xml-p2', 'action': 'replace',
             'selectors': [['q1/option/A/0', 'q1/option/B/0']]},
            {'paragraph_id': 'xml-p3', 'action': 'replace', 'selectors': ['q1/option/C/0']}]
        value = question()
        value['kind'] = 'single_choice'
        value['options'] = [{'id': key, 'content': [{'type': 'text', 'text': '新' + key}]}
            for key in 'ABC']
        return raw, bindings, value

    def test_render_consumes_each_atom_and_preserves_labels_spacing(self):
        raw, bindings, value = self.fixture()
        manifest = compile_native_manifest(raw, {}, bindings)
        data = render_native_public(raw, {}, manifest, [value])
        self.assertEqual([p.text for p in Document(BytesIO(data)).paragraphs][1:],
            ['A．新A    B．新B', 'C．新C'])
        requirements = content_requirements(manifest, {'q1': 'slot'})['slot']
        self.assertEqual([r['component_path'] for r in requirements],
            ['prompt/0', 'option/A/0', 'option/B/0', 'option/C/0'])

    def test_reject_arbitrary_paths_owners_duplicates_order_and_missing_source(self):
        for selectors in [['q1/prompt/0', 'q1/option/B/0'],
                ['q1/option/A/0', 'q2/option/B/0'],
                ['q1/option/A/0', 'q1/option/A/0'],
                ['q1/option/B/0', 'q1/option/A/0']]:
            with self.assertRaises(ValueError): flatten_selectors([selectors])
        for text in ['无标签原文', 'A．甲 B．乙', 'A．甲    C．丙', 'A．甲    B．乙    C．丙']:
            with self.assertRaises(ValueError):
                source_option_layout(text, ['q1/option/A/0', 'q1/option/B/0'])

    def test_duplicate_and_unmapped_public_atoms_remain_errors(self):
        raw, bindings, value = self.fixture()
        value['options'].append({'id': 'D', 'content': [{'type': 'text', 'text': '新D'}]})
        manifest = compile_native_manifest(raw, {}, bindings)
        with self.assertRaisesRegex(ValueError, 'PUBLIC_CONTENT_UNMAPPED'):
            render_native_public(raw, {}, manifest, [value])
        value['options'].pop()
        bindings[2]['selectors'] = ['q1/option/A/0']
        manifest = compile_native_manifest(raw, {}, bindings)
        with self.assertRaisesRegex(ValueError, 'MISSING_OR_DUPLICATE'):
            render_native_public(raw, {}, manifest, [value])

    def test_both_contracts_and_final_strict_keep_nested_selector_patterns(self):
        from tools.deepseek_json_contract import output_schema
        root = Path(__file__).resolve().parents[1]
        native = json.loads((root / 'contracts/native-template-bindings-v1.schema.json').read_text())
        canonical = json.loads((root / 'contracts/template-structure-v1.schema.json').read_text())
        variants = [native['$defs']['binding']['properties']['selectors']['items'],
            canonical['properties']['native_binding_proposal']['anyOf'][0]['properties']['bindings']['items']['properties']['selectors']['items'],
            output_schema('template_structure_parser')['properties']['native_binding_proposal']['anyOf'][0]['properties']['bindings']['items']['properties']['selectors']['items']]
        for schema in variants:
            jsonschema.validate(['q1/option/A/0', 'q1/option/B/0'], schema)
            self.assertIn('pattern', schema['anyOf'][1]['items'])
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(['q1/prompt/0', 'q1/option/B/0'], schema)

    def test_original_word_parts_preserve_paragraph_geometry_in_isolated_render(self):
        path = Path('uploads/templates/2b12d157-5b0c-43af-8928-ed2ad002d63a/80b2a523-f38c-4dba-a02f-0f9e669c100d.docx')
        if not path.is_file(): self.skipTest('Authorized local original Word is unavailable')
        raw = path.read_bytes()
        _, paragraphs = source_tree(raw)
        targets = {18: 'q4', 22: 'q5', 25: 'q6', 32: 'q8'}
        document = Document()
        body = document._element.body
        questions, bindings = [], []
        for index, owner in targets.items():
            value = question(); value['local_id'] = owner; value['kind'] = 'single_choice'
            document.add_paragraph('题面')
            bindings.append({'paragraph_id': f'xml-p{len(bindings)+1}', 'action': 'replace',
                'selectors': [f'{owner}/prompt/0']})
            value['options'] = [{'id': key, 'content': [{'type': 'text', 'text': owner + key}]}
                for key in 'ABC']
            questions.append(value)
            for offset in (0, 1):
                original = paragraphs[f'xml-p{index + offset}']
                node = copy.deepcopy(original); body.insert(len(body) - 1, node)
                selectors = [[f'{owner}/option/A/0', f'{owner}/option/B/0']] if offset == 0 else [f'{owner}/option/C/0']
                validate_source_selector(ET.fromstring(ET.tostring(node)), selectors)
                bindings.append({'paragraph_id': f'xml-p{len(bindings)+1}', 'action': 'replace', 'selectors': selectors})
        out = BytesIO(); document.save(out); isolated = out.getvalue()
        manifest = compile_native_manifest(isolated, {}, bindings)
        result = render_native_public(isolated, {}, manifest, questions)
        _, before = source_tree(isolated); _, after = source_tree(result)
        for identifier, old in before.items():
            if old.find('w:pPr', NS) is None: continue
            self.assertEqual(ET.tostring(old.find('w:pPr', NS)), ET.tostring(after[identifier].find('w:pPr', NS)))
        rendered = [p.text for p in Document(BytesIO(result)).paragraphs]
        for index, owner in enumerate(targets.values()):
            original = ''.join(n.text or '' for n in parts(paragraphs[f'xml-p{list(targets)[index]}'])[0])
            spacing = source_option_layout(original, [f'{owner}/option/A/0', f'{owner}/option/B/0'])[0][1]
            self.assertEqual(rendered[index * 3 + 1], f'A．{owner}A{spacing}B．{owner}B')
            self.assertEqual(rendered[index * 3 + 2], f'C．{owner}C')
