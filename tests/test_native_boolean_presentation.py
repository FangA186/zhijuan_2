"""Boolean choices remain visible while candidate and strict atom guard stay intact."""
from copy import deepcopy
from io import BytesIO
import unittest

from docx import Document
from services.reference_layout.native_boolean_presentation import compose_boolean_options
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_public import public_atoms
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import question, source


def boolean():
    value = question(); value.update(local_id='generated', kind='true_false')
    value['options'] = [{'id': key, 'content': [{'type': 'text', 'text': text}]}
        for key, text in [('yes', '判断正确'), ('no', '判断错误')]]
    return value


class NativeBooleanPresentationTests(unittest.TestCase):
    def setUp(self):
        self.raw = source('1．旧判断题')
        self.structure = {'sections': [{'questions': [{'id': 'q1', 'number_label': '1'}]}]}
        self.manifest = compile_native_manifest(self.raw, self.structure, [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']}])
        self.mapping = {'q1/prompt/0': 'generated/prompt/0'}

    def test_both_exact_option_texts_visible_in_source_container_and_candidate_unchanged(self):
        value = boolean(); before = deepcopy(value); report = {}
        rendered = render_native_public(self.raw, self.structure, self.manifest, [value],
            question_aliases={'q1': 'generated'}, selector_aliases=self.mapping, presentation_report=report)
        self.assertEqual(value, before)
        self.assertEqual(Document(BytesIO(rendered)).paragraphs[0].text,
            '1．新的公开题面（A.判断正确 / B.判断错误）')
        self.assertEqual(report['version'], 'native-boolean-inline.v1')
        self.assertEqual(report['compositions'][0]['consumed_option_atoms'],
            ['generated/option/yes/0', 'generated/option/no/0'])
        self.assertEqual(report['compositions'][0]['source_selector'], 'q1/prompt/0')

    def test_unsupported_option_assets_multiblock_or_missing_container_fail_closed(self):
        for content in ([{'type': 'asset', 'asset_id': 'id', 'alt': '公开图'}],
                [{'type': 'text', 'text': '甲'}, {'type': 'text', 'text': '乙'}]):
            value = boolean(); value['options'][0]['content'] = content
            with self.assertRaisesRegex(ValueError, 'OPTIONS_UNSUPPORTED'):
                compose_boolean_options([value], public_atoms([value]), self.mapping)
        value = boolean()
        with self.assertRaisesRegex(ValueError, 'CONTAINER_AMBIGUOUS'):
            compose_boolean_options([value], public_atoms([value]), {})

    def test_explicit_mapped_option_atoms_are_not_composed_or_removed(self):
        value = boolean(); atoms = public_atoms([value]); mapping = {**self.mapping,
            'q1/option/A/0': 'generated/option/yes/0', 'q1/option/B/0': 'generated/option/no/0'}
        result, report = compose_boolean_options([value], atoms, mapping)
        self.assertEqual(result, atoms)
        self.assertEqual(report['compositions'], [])

    def test_no_generic_extra_atom_ignore_and_nonboolean_choices_not_composed(self):
        value = boolean(); value['kind'] = 'single_choice'
        with self.assertRaisesRegex(ValueError, 'PUBLIC_CONTENT_UNMAPPED'):
            render_native_public(self.raw, self.structure, self.manifest, [value],
                question_aliases={'q1': 'generated'}, selector_aliases=self.mapping)
        value = boolean(); value['prompt'].append({'type': 'text', 'text': '额外公开文字'})
        with self.assertRaisesRegex(ValueError, 'PUBLIC_CONTENT_UNMAPPED'):
            render_native_public(self.raw, self.structure, self.manifest, [value],
                question_aliases={'q1': 'generated'}, selector_aliases=self.mapping)
