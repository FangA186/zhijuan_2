"""System metadata images cannot become a route for arbitrary source content."""
from unittest import TestCase
from services.workbench.native_system_assets import compile_system_assets, system_assets_identity, public_system_assets
from tests.test_native_binding_input_forms import SystemFormTests


class SystemAssetsTest(TestCase):
    def fixture(self):
        source, bundle = SystemFormTests().fixture()
        segment = bundle['segments'][0]
        binding = {'paragraph_id': segment['paragraph_id'], 'selectors': [None],
            'images': {segment['image_relationship_id']: 'context/student_fields'}}
        return source, bundle, [binding]

    def test_source_bound_system_image_is_frozen_and_fresh(self):
        source, bundle, bindings = self.fixture()
        proofs = compile_system_assets(source, bundle, bindings)
        record = {'manifest': {'entries': bindings}, 'system_assets': proofs}
        self.assertEqual(set(system_assets_identity(source, bundle, record)), {'system_assets_digest'})
        assets, resolver = public_system_assets(record)
        block = assets['context/student_fields']
        self.assertTrue(resolver(block['asset_id'], block['alt']).startswith(b'\x89PNG'))
        with self.assertRaises(ValueError): resolver(block['asset_id'], 'private other alt')
        record['system_assets'][0]['fields'] = ['姓名', '座号']
        with self.assertRaisesRegex(ValueError, 'RECORD_CHANGED'):
            system_assets_identity(source, bundle, record)

    def test_other_source_image_cannot_use_system_selector(self):
        source, bundle, bindings = self.fixture()
        bindings[0]['paragraph_id'] = 'xml-p99'
        with self.assertRaisesRegex(ValueError, 'NOT_PROVEN'):
            compile_system_assets(source, bundle, bindings)

    def test_known_system_source_cannot_be_relabelled_question_or_excluded(self):
        source, bundle, bindings = self.fixture()
        bindings[0]['images'] = {next(iter(bindings[0]['images'])): 'q1/prompt/0'}
        with self.assertRaisesRegex(ValueError, 'NOT_PROVEN'):
            compile_system_assets(source, bundle, bindings)
        with self.assertRaisesRegex(ValueError, 'NOT_PROVEN'):
            compile_system_assets(source, bundle, [])

    def test_system_image_is_not_text_or_model_semantics(self):
        source, bundle, bindings = self.fixture()
        bindings[0]['selectors'] = ['context/student_fields']
        with self.assertRaisesRegex(ValueError, 'TEXT_SELECTOR_FORBIDDEN'):
            compile_system_assets(source, bundle, bindings)
        from services.workbench.native_asset_semantics import validate_asset_semantics
        self.assertEqual(validate_asset_semantics({}, bindings, {}), {})
        with self.assertRaisesRegex(ValueError, 'SEMANTICS_REQUIRED'):
            validate_asset_semantics({'context/student_fields': {}}, bindings, {})
