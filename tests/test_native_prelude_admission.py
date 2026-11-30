"""Actual compiler/freeze and strict model schema enforce service-proven prelude slots."""
import copy
import hashlib
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
import jsonschema
from services.workbench.native_template_workflow import compile_proposal, freeze_native
from services.workbench.native_proposal import strict_proposal
from tests.native_prelude_fixtures import fixture


class PreludeAdmissionTests(unittest.TestCase):
    def setUp(self):
        self.source, self.structure, self.bindings = fixture()
        sha = hashlib.sha256(self.source).hexdigest()
        self.bundle = {'assets': [{'role': 'original', 'filename': 'source.docx',
                                  'storage_key': 'template/source.docx', 'sha256': sha}]}
        self.normalization = {'manifest': {'schema_version': 1,
            'validator': 'native-source-normalization.v1', 'original_sha256': sha, 'normalized_sha256': sha,
            'accepted': True, 'publication_approved': False, 'visual_status': 'MECHANICAL_EQUIVALENCE_PASS',
            'equivalence': {'status': 'PASS', 'accepted': True}},
            'artifact': {'asset_id': 'variant', 'storage_key': 'template/variant.docx', 'sha256': sha,
                        'media_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}}
        self.proposal = {'schema_version': 1, 'source_sha256': sha, 'student_section_id': None,
                         'bindings': self.bindings, 'asset_semantics': {}}
        self.roles = [{'selector': 'q1/prompt/0', 'role': 'question_heading', 'label_owner_id': 'q1'},
                      {'selector': 'q1/prompt/1', 'role': 'question_stem', 'label_owner_id': None}]
        self.patch = patch('services.workbench.native_template_workflow.TemplateFileStore',
                           return_value=Mock(read=Mock(return_value=self.source)))
        self.patch.start(); self.addCleanup(self.patch.stop)

    def test_real_compiler_adds_freeze_bound_proof_and_rejects_metadata_as_q1(self):
        record = compile_proposal(self.bundle, self.structure, self.proposal,
            normalization=self.normalization, semantic_profile={'component_roles': self.roles})
        self.assertEqual(len(record['prelude_context']['parts']), 6)
        snapshot = freeze_native(record, self.structure, self.bundle)
        self.assertIn('prelude_context_digest', snapshot)
        bad = copy.deepcopy(self.proposal)
        bad['bindings'][0]['selectors'] = ['q1/prompt/2']
        with self.assertRaisesRegex(ValueError, 'PRELUDE_CONTEXT_BINDING_REQUIRED'):
            compile_proposal(self.bundle, self.structure, bad,
                normalization=self.normalization, semantic_profile={'component_roles': self.roles})
        changed = copy.deepcopy(record); changed['prelude_context']['parts'][0]['text_digest'] = 'changed'
        with self.assertRaisesRegex(ValueError, 'PRELUDE_CONTEXT_PROOF_CHANGED'):
            freeze_native(changed, self.structure, self.bundle)

    def test_native_schema_allows_new_context_only_for_text_not_images_or_roles(self):
        schema = json.loads(Path('contracts/native-semantic-rebind-v1.schema.json').read_text())
        payload = strict_proposal({**self.proposal, 'component_roles': self.roles})
        jsonschema.validate(payload, schema)
        for kind in ('image', 'role', 'unknown'):
            bad = copy.deepcopy(payload)
            if kind == 'image':
                bad['bindings'][0]['images'] = [{'relationship_id': 'rId1', 'selector': 'context/academic_term'}]
            if kind == 'role':
                bad['component_roles'].append({'selector': 'context/academic_term', 'role': 'question_stem', 'label_owner_id': None})
            if kind == 'unknown':
                bad['bindings'][0]['selectors'] = ['context/student_name']
            with self.subTest(kind=kind), self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate(bad, schema)

    def test_legacy_without_normalization_cannot_assert_new_context(self):
        with self.assertRaisesRegex(ValueError, 'PRELUDE_CONTEXT_SOURCE_NOT_PROVEN'):
            compile_proposal(self.bundle, self.structure, self.proposal,
                             semantic_profile={'component_roles': self.roles})
