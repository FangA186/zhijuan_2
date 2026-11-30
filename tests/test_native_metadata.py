"""Finite combined metadata atoms and bounded source-proven correction."""
import copy
import hashlib
import json
from io import BytesIO
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import jsonschema
from docx import Document

from services.reference_layout.native_context import native_public_context
from services.reference_layout.native_render import render_native_public
from services.workbench.native_metadata import bind_metadata, corrected_metadata
from services.workbench.native_template_workflow import compile_proposal
from tests.test_native_template_workflow import fixture
from tests.test_native_public_renderer import question, source


class NativeMetadataTests(unittest.TestCase):
    def setUp(self):
        _, self.bundle, structure, proposal = fixture()
        self.raw = source('三年级语文', '旧题面', '私有答案')
        self.bundle['assets'][0]['sha256'] = hashlib.sha256(self.raw).hexdigest()
        proposal['source_sha256'] = self.bundle['assets'][0]['sha256']
        proposal['bindings'].insert(0, {'paragraph_id': 'xml-p1', 'action': 'replace',
            'selectors': [None], 'images': {}})
        proposal['bindings'][1]['paragraph_id'] = 'xml-p2'
        proposal['bindings'][2]['paragraph_id'] = 'xml-p3'
        structure['unresolved'] = [{'field': 'native_binding_proposal.bindings.xml-p1', 'reason': '合并标题'},
            {'field': 'header.duration_minutes', 'reason': '待确认'}]
        self.patch = patch('services.workbench.native_template_workflow.TemplateFileStore',
            return_value=Mock(read=Mock(return_value=self.raw)))
        self.patch.start(); self.addCleanup(self.patch.stop)
        record = compile_proposal(self.bundle, structure, proposal)
        self.session = {'version': 2, 'state': {'structure': structure, 'native_template': record,
            'task': {'status': 'COMPLETED'}, 'workflow': {'stage': 'specification',
                'draft': {'grade_label': '三年级', 'subject_label': '语文'}}}}
        self.hashes = (record['manifest']['source_sha256'], record['manifest']['manifest_digest'])

    def test_derived_context_and_real_render_exclude_source_answer(self):
        before = copy.deepcopy(self.session)
        structure, record = corrected_metadata(self.session, self.bundle, *self.hashes)
        self.assertEqual(self.session, before)
        self.assertEqual(structure['version'], 2)
        self.assertEqual(structure['unresolved'], before['state']['structure']['unresolved'][1:])
        context = native_public_context({'grade_label': '三年级', 'subject_label': '语文'}, {})
        rendered = render_native_public(self.raw, structure, record['manifest'], [question()], public_context=context)
        texts = [p.text for p in Document(BytesIO(rendered)).paragraphs]
        self.assertEqual(texts, ['三年级语文', '新的公开题面'])
        self.assertEqual(record['system_validation']['status'], 'DRAFT_ONLY_READY')
        self.assertFalse(record['system_validation']['publication_approved'])

    def test_missing_context_component_never_creates_partial_heading(self):
        for spec in ({'grade_label': '三年级'}, {'subject_label': '语文'},
                {'grade_label': '三年级', 'subject_label': ' '}):
            self.assertNotIn('context/grade_subject_label', native_public_context(spec, {}))

    def test_source_metadata_mismatch_active_task_and_stale_hash_rejected(self):
        for field, value in [('grade_label', '四年级'), ('subject_label', '数学')]:
            session = copy.deepcopy(self.session)
            session['state']['workflow']['draft'][field] = value
            with self.assertRaisesRegex(ValueError, '无法唯一证明'):
                corrected_metadata(session, self.bundle, *self.hashes)
        for status in ('QUEUED', 'RUNNING', 'RECONCILING'):
            session = copy.deepcopy(self.session); session['state']['task']['status'] = status
            with self.assertRaisesRegex(ValueError, '仍在执行'):
                corrected_metadata(session, self.bundle, *self.hashes)
        with self.assertRaisesRegex(ValueError, '版本已变化'):
            corrected_metadata(self.session, self.bundle, '0' * 64, self.hashes[1])

    def test_scope_requires_exact_unresolved_and_preserves_nonheading(self):
        session = copy.deepcopy(self.session)
        session['state']['structure']['unresolved'] = []
        record = session['state']['native_template']
        proposal = {'schema_version': 1, 'source_sha256': self.hashes[0],
            'student_section_id': None, 'asset_semantics': {}, 'bindings': [
                {k: v for k, v in entry.items() if k != 'node_hash'}
                for entry in record['manifest']['entries']]}
        session['state']['native_template'] = compile_proposal(self.bundle,
            session['state']['structure'], proposal)
        hashes = (self.hashes[0], session['state']['native_template']['manifest']['manifest_digest'])
        with self.assertRaisesRegex(ValueError, '唯一对应'):
            corrected_metadata(session, self.bundle, *hashes)

    def test_service_saves_through_versioned_repository_with_full_native_record(self):
        repo, docs = Mock(), Mock()
        repo.get.return_value = self.session
        repo.save_structure.return_value = True
        docs.get_source_bundle.return_value = self.bundle
        bind_metadata('session', 2, *self.hashes, repository=repo, document_repository=docs)
        args, kwargs = repo.save_structure.call_args
        self.assertEqual(args[:2], ('session', 2))
        self.assertEqual(args[2]['version'], 2)
        self.assertEqual(kwargs['native_template']['system_validation']['status'], 'DRAFT_ONLY_READY')
        repo.reset_mock()
        with self.assertRaises(RuntimeError):
            bind_metadata('session', 1, *self.hashes, repository=repo, document_repository=docs)
        repo.save_structure.assert_not_called()

    def test_final_provider_and_both_canonical_contracts_accept_only_finite_atom(self):
        from tools.deepseek_json_contract import output_schema
        root = Path(__file__).resolve().parents[1]
        native = json.loads((root / 'contracts/native-template-bindings-v1.schema.json').read_text())
        canonical = json.loads((root / 'contracts/template-structure-v1.schema.json').read_text())
        schemas = [native['$defs']['binding']['properties']['selectors']['items'],
            canonical['properties']['native_binding_proposal']['anyOf'][0]['properties']['bindings']['items']['properties']['selectors']['items'],
            output_schema('template_structure_parser')['properties']['native_binding_proposal']['anyOf'][0]['properties']['bindings']['items']['properties']['selectors']['items']]
        for schema in schemas:
            jsonschema.validate('context/grade_subject_label', schema)
            with self.assertRaises(jsonschema.ValidationError):
                jsonschema.validate('context/arbitrary_heading', schema)
