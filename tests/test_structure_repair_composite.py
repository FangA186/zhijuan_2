"""Source-proven AB containers are the only null parts repair may populate."""
from copy import deepcopy
from io import BytesIO
import unittest
from docx import Document
from services.workbench.structure_repair_composite import composite_scope, validate_composite_delta


class RepairCompositeTests(unittest.TestCase):
    def fixture(self):
        doc = Document()
        for text in ['4. Synthetic prompt', 'A. New alpha    B. New beta', 'C. New gamma', '5. Next']:
            doc.add_paragraph(text)
        output = BytesIO(); doc.save(output)
        structure = {'sections': [{'questions': [{'id': 'q4', 'number_label': '4', 'kind': 'single_choice'}]}]}
        proposal = {'bindings': [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q4/prompt/0'], 'images': {}},
            {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': [None], 'images': {}},
            {'paragraph_id': 'xml-p3', 'action': 'replace', 'selectors': ['q4/option/C/0'], 'images': {}}]}
        return output.getvalue(), structure, proposal

    def test_exact_source_option_layout_is_a_frozen_ordered_repair_scope(self):
        source, structure, proposal = self.fixture()
        scope = composite_scope(source, structure, proposal)
        expected = ['q4/option/A/0', 'q4/option/B/0']
        self.assertEqual(scope['xml-p2']['parts'], {'0': expected})
        after = deepcopy(proposal); after['bindings'][1]['selectors'] = [expected]
        validate_composite_delta(proposal, after, scope)
        self.assertEqual(after, proposal)
        for values in [list(reversed(expected)), ['q4/option/A/0'], ['other/option/A/0', 'other/option/B/0']]:
            after = deepcopy(proposal); after['bindings'][1]['selectors'] = [values]
            with self.assertRaises(ValueError): validate_composite_delta(proposal, after, scope)

    def test_disagreeing_number_or_nonchoice_type_does_not_expand_scope(self):
        source, structure, proposal = self.fixture()
        structure['sections'][0]['questions'][0]['number_label'] = '3'
        self.assertFalse(composite_scope(source, structure, proposal))
        structure['sections'][0]['questions'][0].update(number_label='4', kind='short_answer')
        self.assertFalse(composite_scope(source, structure, proposal))
