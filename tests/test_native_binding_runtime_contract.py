"""Real runtime/compiler contract with synthetic storage and no model/subprocess calls."""
import hashlib
from datetime import datetime, timedelta, timezone
import unittest
from unittest.mock import Mock, patch
from services.workbench.native_binding_runtime import NativeBindingRuntime
from services.workbench.native_binding_compile import compile_initial_binding
from services.workbench.native_proposal import strict_proposal
from services.reference_layout.native_textboxes import strip_auto_binding_metadata
from tests.test_native_semantics_v2 import fixture


class NativeBindingRuntimeContractTests(unittest.TestCase):
    def setUp(self):
        self.raw, self.structure, self.manifest, self.roles = fixture()
        self.structure.update(template_id='template', version=1)
        sha = hashlib.sha256(self.raw).hexdigest()
        self.bundle = {'complete': True, 'errors': [], 'assets': [
            {'role': 'original', 'filename': 'original.docx', 'storage_key': 'template/original.docx', 'sha256': sha}]}
        self.proof = {'schema_version': 1, 'validator': 'native-source-normalization.v1',
            'original_sha256': sha, 'normalized_sha256': sha, 'accepted': True,
            'visual_status': 'MECHANICAL_EQUIVALENCE_PASS', 'publication_approved': False,
            'equivalence': {'status': 'PASS', 'accepted': True}}
        artifact = {'asset_id': 'normalized', 'storage_key': 'template/normalized.docx', 'sha256': sha,
                    'media_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}
        self.normalization = {'manifest': self.proof, 'artifact': artifact}
        self.store = Mock(read=Mock(return_value=self.raw), save=Mock(return_value=artifact))
        self.job = {'job_id': 'binding', 'template_id': 'template', 'original_sha256': sha,
            'native_frozen_structure': self.structure,
            'deadline_utc': (datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()}

    def test_real_prepare_builds_request_locally_and_never_calls_transport(self):
        adapter = Mock()
        runtime = NativeBindingRuntime(adapter)
        with patch('services.workbench.native_template_workflow.TemplateFileStore', return_value=self.store), \
             patch('services.template_search.storage.TemplateFileStore', return_value=self.store), \
             patch('services.reference_layout.native_source_normalization_prepare.prepare_equivalent_native_source',
                   return_value=(self.raw, self.proof)):
            normalized = runtime.prepare(self.job, self.bundle)
            request = runtime._request({**self.job, **normalized}, self.bundle)
        adapter.run_stage.assert_not_called()
        adapter._template_parser_transport._request.assert_not_called()
        self.assertEqual(request.task_ref, 'workbench-structure-binding')
        self.assertEqual(request.role, 'template_semantic_rebind')
        self.assertEqual(request.max_iterations, 1)
        self.assertEqual(request.input_payload['input']['mode'], 'initial_native_binding')
        self.assertNotIn('previous_bindings', request.input_payload['input'])

    def test_real_initial_compiler_preserves_normalization_and_never_mutates_structure(self):
        payload = strict_proposal({'schema_version': 1, 'source_sha256': hashlib.sha256(self.raw).hexdigest(),
            'student_section_id': self.manifest.get('student_section_id'),
            'bindings': [strip_auto_binding_metadata(e) for e in self.manifest['entries']],
            'asset_semantics': {}, 'component_roles': self.roles})
        before = repr(self.structure)
        with patch('services.workbench.native_template_workflow.TemplateFileStore', return_value=self.store):
            record = compile_initial_binding(self.bundle, self.structure, payload, normalization=self.normalization)
        self.assertEqual(record['source_normalization'], self.normalization)
        self.assertEqual(record['semantic_profile']['version'], 3)
        self.assertEqual(repr(self.structure), before)
