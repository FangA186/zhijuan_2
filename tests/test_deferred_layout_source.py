"""Direct-material drafts retain frozen reference identity without legacy parsing."""
from copy import deepcopy
import unittest
from services.draft_first.layout_source import layout_structure, validate_layout_source
from services.workbench.repository import WorkbenchConflict


class DeferredSourceTests(unittest.TestCase):
    def setUp(self):
        self.state = {'material_reference_id': 'reference'}
        self.refs = {'template_id': 'reference', 'source_revision': 'revision',
                     'converted_sha256': 'abc'}
        self.spec = {'content_outline': {'reference_template_id': 'reference',
            'reference_structure_deferred': True, 'reference_content_mode': 'questions'},
            'layout_preferences': {'layout_profile': {'source': deepcopy(self.refs)}}}

    def test_direct_material_source_without_legacy_structure(self):
        source = layout_structure(self.state, self.spec)
        self.assertEqual(source['template_id'], 'reference')
        self.assertEqual(source['source_revision'], 'revision')
        self.assertEqual(source['sections'], [])
        validate_layout_source(source, self.spec, self.refs)

    def test_changed_selection_is_rejected(self):
        for value in ('other', None):
            with self.subTest(value=value):
                self.state['material_reference_id'] = value
                with self.assertRaises((ValueError, WorkbenchConflict)):
                    layout_structure(self.state, self.spec)

    def test_missing_or_mismatched_frozen_identity_is_rejected(self):
        for key, value in [('template_id', 'other'), ('source_revision', None), ('converted_sha256', None)]:
            with self.subTest(key=key):
                spec = deepcopy(self.spec)
                spec['layout_preferences']['layout_profile']['source'][key] = value
                with self.assertRaises((ValueError, WorkbenchConflict)):
                    layout_structure(self.state, spec)

    def test_current_source_must_match_frozen_version_and_bytes(self):
        source = layout_structure(self.state, self.spec)
        for key in ('template_id', 'source_revision', 'converted_sha256'):
            with self.subTest(key=key), self.assertRaises(WorkbenchConflict):
                validate_layout_source(source, self.spec, {**self.refs, key: 'changed'})

    def test_legacy_missing_structure_does_not_get_new_fallback(self):
        self.spec['content_outline'].pop('reference_structure_deferred')
        with self.assertRaises(ValueError):
            layout_structure(self.state, self.spec)
