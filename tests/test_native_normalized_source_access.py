"""Every native consumer is bound to the same admitted variant; originals remain default."""
import copy
import hashlib
from io import BytesIO
import unittest
from unittest.mock import Mock, patch
from zipfile import ZipFile
from tests.test_native_template_workflow import fixture
from services.workbench.native_template_workflow import (
    native_source, parser_native_input, compile_proposal, freeze_native, recompile_structure)
from services.workbench.native_source_access import normalization_identity


class NormalizedNativeSourceTests(unittest.TestCase):
    def setUp(self):
        original, self.bundle, self.structure, self.proposal = fixture()
        buffer = BytesIO(original)
        with ZipFile(buffer, 'a') as package:
            package.comment = b'synthetic equivalent fixture'
        normalized = buffer.getvalue()
        self.original, self.normalized = original, normalized
        self.bundle['assets'][0]['storage_key'] = 'template/original.docx'
        sha = lambda data: hashlib.sha256(data).hexdigest()
        self.normalization = {'manifest': {'schema_version': 1,
            'validator': 'native-source-normalization.v1', 'original_sha256': sha(original),
            'normalized_sha256': sha(normalized), 'accepted': True, 'publication_approved': False,
            'visual_status': 'MECHANICAL_EQUIVALENCE_PASS', 'equivalence': {'status': 'PASS', 'accepted': True}},
            'artifact': {'asset_id': 'normalized', 'storage_key': 'template/normalized.docx',
                'media_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                'sha256': sha(normalized)}}
        self.data = {'template/original.docx': original, 'template/normalized.docx': normalized}
        self.store = Mock(read=Mock(side_effect=lambda key: self.data[key]))
        self.patch = patch('services.workbench.native_template_workflow.TemplateFileStore', return_value=self.store)
        self.patch.start(); self.addCleanup(self.patch.stop)

    def test_default_is_exact_original_and_variant_requires_full_mechanical_identity(self):
        self.assertEqual(native_source(self.bundle), self.original)
        self.assertEqual(native_source(self.bundle, normalization=self.normalization), self.normalized)
        for key, value in [('original_sha256', 'b'*64), ('normalized_sha256', 'c'*64),
                ('accepted', False), ('visual_status', 'REVIEW'), ('validator', 'prototype')]:
            changed = copy.deepcopy(self.normalization)
            changed['manifest'][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                native_source(self.bundle, normalization=changed)
        changed = copy.deepcopy(self.normalization)
        changed['manifest']['equivalence']['status'] = 'FAIL'
        with self.assertRaises(ValueError): native_source(self.bundle, normalization=changed)

    def test_cross_source_artifact_or_tampered_bytes_cannot_be_read(self):
        changed = copy.deepcopy(self.normalization)
        changed['artifact']['storage_key'] = 'other/normalized.docx'
        with self.assertRaises(ValueError): native_source(self.bundle, normalization=changed)
        traversal = copy.deepcopy(self.normalization)
        traversal['artifact'].update(asset_id='../other', storage_key='template/../other.docx')
        with self.assertRaises(ValueError): native_source(self.bundle, normalization=traversal)
        self.data['template/normalized.docx'] += b'changed'
        with self.assertRaises(ValueError): native_source(self.bundle, normalization=self.normalization)

    def test_compile_freeze_recompile_and_semantic_input_share_variant(self):
        self.proposal['source_sha256'] = hashlib.sha256(self.normalized).hexdigest()
        record = compile_proposal(self.bundle, self.structure, self.proposal, normalization=self.normalization)
        snapshot = freeze_native(record, self.structure, self.bundle)
        for key, value in normalization_identity(self.normalization).items():
            self.assertEqual(record[key], value); self.assertEqual(snapshot[key], value)
        self.assertEqual(snapshot['source_sha256'], hashlib.sha256(self.normalized).hexdigest())
        inventory = parser_native_input(self.bundle, normalization=self.normalization)
        self.assertEqual(inventory['source_sha256'], snapshot['source_sha256'])
        from services.workbench.native_semantic_compiler import semantic_rebind_input
        semantic = semantic_rebind_input(self.bundle, self.structure, record)
        self.assertEqual(semantic['native_source']['source_sha256'], snapshot['source_sha256'])
        changed = copy.deepcopy(self.structure); changed['version'] = 2
        rebound = recompile_structure(record, self.structure, changed, self.bundle)
        self.assertEqual(rebound['source_normalization'], self.normalization)
        mutated = copy.deepcopy(record); mutated['source_normalization']['artifact']['extra'] = 'changed'
        with self.assertRaises(ValueError): freeze_native(mutated, self.structure, self.bundle)

    def test_legacy_snapshot_has_no_normalization_fields(self):
        record = compile_proposal(self.bundle, self.structure, self.proposal)
        snapshot = freeze_native(record, self.structure, self.bundle)
        self.assertNotIn('source_normalization', record)
        self.assertNotIn('source_normalization_digest', snapshot)

    def test_vision_source_accessor_uses_semantic_record_normalization(self):
        from services.workbench.native_vision_inputs import parser_vision_inputs
        with patch('services.workbench.native_vision_inputs.native_source', return_value=None) as source:
            self.assertEqual(parser_vision_inputs(self.bundle,
                {'semantic_original_native': {'source_normalization': self.normalization}}), ())
        self.assertEqual(source.call_args.kwargs['normalization'], self.normalization)

    def test_mirror_inventory_never_duplicates_canonical_private_parts(self):
        inventory = {'paragraphs': [{'paragraph_id': 'canonical'}, {'paragraph_id': 'mirror', 'mirror_of': 'canonical'}]}
        from lxml import etree as ET
        word = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
        root = ET.Element(word+'document')
        canonical = ET.fromstring('<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:r><w:t>canonical</w:t></w:r></w:p>')
        with patch('services.workbench.native_source_input.native_source_inventory', return_value=inventory), \
             patch('services.workbench.native_source_input.source_tree', return_value=(root, {'canonical': canonical, 'mirror': canonical})), \
             patch('services.workbench.native_parser_images.attach_private_images', side_effect=lambda inventory, *_: inventory):
            result = parser_native_input(self.bundle)
        self.assertEqual(result['paragraphs'][0]['private_inline_text'], ['canonical'])
        self.assertEqual(result['paragraphs'][1]['private_inline_text'], [])
        self.assertEqual(result['paragraphs'][1]['mirror_of'], 'canonical')
