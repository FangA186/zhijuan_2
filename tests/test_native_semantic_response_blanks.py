"""Source-proven response blanks cannot be turned into filled student answers."""
from copy import deepcopy
from io import BytesIO
import unittest
from docx import Document
from tests.test_native_semantics_v2 import fixture
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_semantics import compile_profile
from services.reference_layout.native_semantics_public import semantic_text_matches
from services.reference_layout.native_semantics_diagnostics import semantic_diagnostics


class NativeResponseBlankTests(unittest.TestCase):
    def test_proven_circled_blank_accepts_only_markers(self):
        raw, structure, manifest, roles = fixture()
        doc = Document(BytesIO(raw))
        doc.tables[0].cell(0, 1).text = '①                                     '
        buf = BytesIO(); doc.save(buf)
        bindings = [{k: v for k, v in e.items() if k != 'node_hash'} for e in manifest['entries']]
        manifest = compile_native_manifest(buf.getvalue(), structure, bindings)
        roles[-3]['role'] = 'response_blank'
        profile = compile_profile(buf.getvalue(), structure, manifest, roles)
        requirement = profile['components']['mg1/prompt/3']
        self.assertTrue(semantic_text_matches('①___', requirement))
        self.assertTrue(semantic_text_matches('①', requirement))
        self.assertFalse(semantic_text_matches('①努力练习', requirement))
        node = {'local_id': 'q1', 'prompt': [{'type': 'text', 'text': '答案'}], 'children': []}
        errors = semantic_diagnostics(node, {'native_content_requirements': [
            {**requirement, 'component_path': 'prompt/0', 'type': 'text'}]})
        self.assertEqual(errors[0]['reason'], 'RESPONSE_BLANK_MARKERS_REQUIRED')
        self.assertNotIn('答案', str(errors))
        wrong = deepcopy(roles); wrong[-3]['role'] = 'table_cell'
        with self.assertRaisesRegex(ValueError, 'RESPONSE_BLANK_ROLE_REQUIRED'):
            compile_profile(buf.getvalue(), structure, manifest, wrong)

    def test_source_words_cannot_be_classified_as_response_blank(self):
        raw, structure, manifest, roles = fixture()
        roles[2]['role'] = 'response_blank'
        with self.assertRaisesRegex(ValueError, 'RESPONSE_BLANK_SOURCE_INVALID'):
            compile_profile(raw, structure, manifest, roles)
