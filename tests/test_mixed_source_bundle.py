"""Supplementary OCR cannot become exam pages, layout, atoms or native source."""
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from services.workbench.mixed_source_bundle import prepare_mixed_source_bundle
from services.workbench.file_reference_content import selected_text, reference_context
from services.workbench.native_template_workflow import native_source
from services.workbench.structure_runtime import TemplateStructureRuntime
from services.template_documents.worker import _prepare_bundle
from tests.mixed_upload_fixtures import files, snapshot_case, Store, extracted


class MixedBundleTests(unittest.TestCase):
    def prepare(self, items=None, indexes=None, extractor=extracted):
        items, snapshot, job = snapshot_case(items, indexes)
        store = Store(items)
        with patch('services.workbench.mixed_source_bundle.prepare_source_bundle', side_effect=extractor):
            bundle = prepare_mixed_source_bundle(snapshot, job, store)
        return items, snapshot, job, store, bundle

    def test_only_primary_has_top_pages_layout_segments_and_aux_is_explicit_context_namespace(self):
        _, _, job, _, bundle = self.prepare()
        self.assertEqual([p['asset_id'] for p in bundle['pages']], ['a1'])
        self.assertEqual([a['asset_id'] for a in bundle['assets']], ['a1'])
        self.assertNotIn('AUX_CHAPTER', json.dumps(bundle['segments']))
        self.assertEqual(bundle['reference_layout']['pages'], ['layout-page'])
        group = bundle['supplementary']['groups'][0]
        self.assertTrue(all(s['context_only'] and s['supplementary'] for s in group['segments']))
        self.assertNotIn('reference_layout', group)
        self.assertNotIn('pages', group)
        context = reference_context(job, bundle=bundle)
        self.assertIn('AUX_CHAPTER_RANGE_ONLY', json.dumps(context))
        self.assertNotIn('MAIN_2_QUESTIONS', json.dumps(context))

    def test_unreadable_aux_group_does_not_poison_primary_but_blocks_parser_before_model(self):
        def broken(prepared, *args, **kwargs):
            result = extracted(prepared, *args, **kwargs)
            if prepared[0]['original_ref']['source_purpose'] == 'supplementary':
                result.update(complete=False, errors=[{'code': 'IMAGE_TEXT_UNREADABLE'}], segments=[])
            return result
        _, snapshot, job, _, bundle = self.prepare(extractor=broken)
        self.assertTrue(bundle['complete']); self.assertEqual(bundle['errors'], [])
        main = {'asset_id': 'a1', 'name': snapshot['file_refs'][1]['filename'],
                'source_sha256': snapshot['file_refs'][1]['sha256'], 'media_type': 'application/pdf'}
        self.assertIn('MAIN_', json.dumps(selected_text(bundle, main)))
        adapter = Mock()
        with patch('services.workbench.reference_page_vision.page_inputs', return_value=((), [])), \
             patch('services.workbench.native_template_workflow.parser_native_input', return_value=None), \
             patch('services.workbench.native_vision_inputs.parser_vision_inputs', return_value=[]):
            runtime = TemplateStructureRuntime(adapter)
            runtime.require_isolated_profile = lambda: None
            with self.assertRaises(ValueError): runtime.parse(job, bundle, lambda _: None, lambda: False)
        adapter.run_stage.assert_not_called()

    def test_current_parser_input_is_main_only_plus_bounded_untrusted_aux_and_no_aux_vision(self):
        _, _, job, _, bundle = self.prepare()
        with patch('services.workbench.reference_page_vision.page_inputs', return_value=((), [])), \
             patch('services.workbench.native_template_workflow.parser_native_input', return_value=None), \
             patch('services.workbench.native_vision_inputs.parser_vision_inputs', return_value=[]) as vision:
            request = TemplateStructureRuntime(SimpleNamespace())._request(job, bundle)
        data = request.input_payload['input']
        self.assertIn('MAIN_', json.dumps(data['source_segments']))
        self.assertNotIn('AUX_', json.dumps(data['source_segments']))
        self.assertIn('AUX_', json.dumps(data['reference_context']))
        self.assertEqual(request.vision_inputs, [])
        self.assertEqual([a['asset_id'] for a in data['uploaded_file_sources']], ['a1'])
        vision.assert_called_once_with(bundle, job)

    def test_primary_docx_not_index_zero_remains_only_native_source_even_with_aux_docx(self):
        items = files(); reordered = [items[0], items[2], ('辅助.docx', items[2][1])]
        _, _, _, store, bundle = self.prepare(reordered, [1])
        store.reads.clear()
        self.assertEqual(native_source(bundle, store), reordered[1][1])
        self.assertEqual(store.reads, ['key1'])

    def test_worker_cold_preparation_uses_frozen_groups_not_old_mixed_validator(self):
        items, snapshot, job = snapshot_case()
        templates = Mock()
        templates.get_source_revision.return_value = job['source_revision']
        templates.save_source_bundle.return_value = True
        with patch('services.template_search.storage.TemplateFileStore', return_value=Store(items)), \
             patch('services.workbench.mixed_source_bundle.prepare_source_bundle', side_effect=extracted):
            bundle = _prepare_bundle(templates, snapshot, job)
        self.assertEqual([a['asset_id'] for a in bundle['assets']], ['a1'])
        templates.save_source_bundle.assert_called_once()

    def test_aux_source_bundle_skips_layout_builder_while_preserving_real_ocr_text(self):
        from services.template_documents.source_bundle import prepare_source_bundle
        from services.template_search.storage import validate_files
        item = files()[0]
        prepared = validate_files([item])
        import hashlib
        prepared[0]['original_ref'] = {'asset_id': 'aux', 'filename': item[0], 'media_type': 'image/png',
            'sha256': hashlib.sha256(item[1]).hexdigest(), 'storage_key': 'aux.png'}
        with patch('services.template_documents.source_bundle.ocr_image', return_value='真实OCR范围'), \
             patch('services.reference_layout.assemble.build_reference_layout') as layout:
            result = prepare_source_bundle(prepared, 'template', Mock(), include_reference_layout=False)
        layout.assert_not_called()
        self.assertTrue(result['complete'])
        self.assertEqual(len(result['pages']), 1)
        self.assertIn('真实OCR范围', json.dumps(result['segments'], ensure_ascii=False))

    def test_context_only_main_placeholder_is_not_unlocked_by_supplementary_flag(self):
        _, snapshot, _, _, bundle = self.prepare()
        bundle['segments'][0].update(context_only=True, supplementary=True)
        ref = {'asset_id': 'a1', 'name': snapshot['file_refs'][1]['filename'],
               'source_sha256': snapshot['file_refs'][1]['sha256'], 'media_type': 'application/pdf'}
        with self.assertRaises(ValueError): selected_text(bundle, ref)


if __name__ == '__main__': unittest.main()
