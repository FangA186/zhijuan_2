import copy
import unittest
from unittest.mock import patch
from services.workbench.structure_capability import (annotate_structure_capability,
    CAPABILITY_FIELD, CAPABILITY_REASON)


class StructureCapabilityTests(unittest.TestCase):
    def test_supported_source_preserves_existing_structure_and_proposal(self):
        structure = {'native_binding_proposal': {'source_sha256': 'a'}, 'unresolved': []}
        with patch('services.workbench.structure_capability.parser_native_capability',
                   return_value={'mode': 'SUPPORTED'}):
            actual, report = annotate_structure_capability(structure, {})
        self.assertIs(actual, structure)
        self.assertIsNone(report)

    def test_structure_only_retains_all_structure_facts_and_appends_trusted_review(self):
        capability = {'mode': 'STRUCTURE_ONLY', 'status': 'REVIEW',
                      'source_sha256': 'source', 'native_binding_supported': False}
        structure = {'header': {'title': 'test'}, 'sections': [{'id': 's1'}],
                     'native_binding_proposal': None, 'unresolved': []}
        before = copy.deepcopy(structure)
        with patch('services.workbench.structure_capability.parser_native_capability', return_value=capability):
            actual, report = annotate_structure_capability(structure, {})
            again, _ = annotate_structure_capability(actual, {})
        self.assertEqual(structure, before)
        self.assertEqual(actual['sections'], before['sections'])
        self.assertEqual(actual['unresolved'], [{'field': CAPABILITY_FIELD, 'reason': CAPABILITY_REASON}])
        self.assertEqual(again, actual)
        self.assertIsNone(actual['native_binding_proposal'])
        self.assertIs(report, capability)

    def test_unsupported_native_proposal_is_rejected_instead_of_silently_cleared(self):
        with patch('services.workbench.structure_capability.parser_native_capability',
                   return_value={'mode': 'STRUCTURE_ONLY'}):
            with self.assertRaisesRegex(ValueError, 'NATIVE_BINDING_UNSUPPORTED_FOR_SOURCE'):
                annotate_structure_capability({'native_binding_proposal': {'bindings': []}}, {})

    def test_unsafe_source_is_never_relabelled_as_capability_fallback(self):
        with patch('services.workbench.structure_capability.parser_native_capability',
                   side_effect=ValueError('source tampered')):
            with self.assertRaisesRegex(ValueError, 'source tampered'):
                annotate_structure_capability({'native_binding_proposal': None}, {})


if __name__ == '__main__': unittest.main()
