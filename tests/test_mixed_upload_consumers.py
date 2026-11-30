"""Purpose-aware downstream reads preserve originals without exposing auxiliary exam content."""
import copy
import json
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from services.workbench.mixed_source_bundle import prepare_mixed_source_bundle
from services.workbench.file_reference_admission import automatic_supplementary_ids, resolve_existing_references
from services.workbench.template_upload_link import link_workbench_upload
from services.template_search.generation import get_reference_text_for_originality
from services.template_search.service import TemplateService
from services.template_documents.service import TemplateDocumentService
from services.workbench.repository import WorkbenchRepository
from tests.mixed_upload_fixtures import snapshot_case, Store, extracted
from tests.file_reference_fixtures import ReferenceConnection


class MixedConsumerTests(unittest.TestCase):
    def setUp(self):
        self.items, self.snapshot, self.job = snapshot_case()
        with patch('services.workbench.mixed_source_bundle.prepare_source_bundle', side_effect=extracted):
            self.bundle = prepare_mixed_source_bundle(self.snapshot, self.job, Store(self.items))
        self.files = {r['asset_id']: {'id': r['asset_id'], 'kind': 'original', 'status': 'READY',
            'name': r['filename'], 'media_type': r['media_type'], 'template_id': 'template'} for r in self.snapshot['file_refs']}

    def connection(self, state=None):
        conn = ReferenceConnection()
        conn.session = (4, state or {})
        original = conn.execute
        def execute(sql, params=()):
            if sql.startswith('SELECT source_revision,source_bundle'):
                conn.calls.append((sql, params))
                return SimpleNamespace(fetchone=lambda: ('revision', self.bundle))
            if sql.startswith('SELECT kind,file'):
                conn.calls.append((sql, params))
                file = self.files.get(params[1]) if params[0] == 'session' else None
                return SimpleNamespace(fetchone=lambda: ('original', file) if file else None)
            return original(sql, params)
        conn.execute = execute
        return conn

    def test_unmentioned_current_aux_is_automatically_bound_for_next_command_under_same_session(self):
        context = {'template_id': 'template', 'source_revision': 'revision',
                   'source_purpose_digest': self.job['source_purpose_digest']}
        conn = self.connection({'upload_source_context': context})
        self.assertEqual(automatic_supplementary_ids(conn, 'session', conn.session[1]), ['a0'])
        jobs = Mock(dsn='fake', psycopg=Mock(connect=Mock(return_value=conn)))
        repo = WorkbenchRepository(jobs); repo.get = Mock(return_value={})
        repo.admit_message('session', 4, 'key', '只总结范围，不生成试卷', 'teacher')
        stored = json.loads(next(args[-1] for sql, args in conn.calls if sql.startswith('INSERT INTO generation_jobs')))
        self.assertEqual([r['asset_id'] for r in stored['file_references']], ['a0'])
        self.assertEqual(stored['file_references'][0]['source_purpose'], 'supplementary')
        self.assertNotIn('AUX_CHAPTER', json.dumps(stored))
        self.assertEqual(automatic_supplementary_ids(conn, 'session', {}), [])

    def test_new_upload_legacy_or_purposed_without_aux_clears_old_auto_context(self):
        old_state = {'upload_source_context': {'template_id': 'old'}}
        for job in ({'job_id': 'new'}, {'job_id': 'new', 'source_purpose_digest': 'new',
                                        'automatic_supplementary_indexes': []}):
            conn = self.connection()
            link_workbench_upload(conn, ('session', old_state), self.snapshot, job)
            state = json.loads(next(args[0] for sql, args in conn.calls if sql.startswith('UPDATE workbench_sessions')))
            self.assertNotIn('upload_source_context', state)
        self.assertIn('upload_source_context', old_state)

    def test_originality_reads_only_primary_even_when_primary_is_not_upload_index_zero(self):
        snapshot = {**self.snapshot, 'source_kind': 'upload', 'complete': True,
                    'completeness_evidence': {'source_complete': True}}
        repo = Mock(); repo.get_confirmation.return_value = {'template_id': 'template', 'template_version': 1}
        repo.get_template.return_value = snapshot
        store = Store(self.items)
        with patch('services.template_search.generation.parse_structure', return_value={'question_text': 'main'}) as parse:
            self.assertEqual(get_reference_text_for_originality('confirmation', repository=repo, files=store), 'main')
        self.assertEqual(store.reads, ['key1'])
        self.assertEqual(parse.call_args.args[0][0]['filename'], '参考卷.pdf')

    def test_aux_original_and_derived_preview_asset_are_readable_but_not_in_primary_namespace(self):
        group = self.bundle['supplementary']['groups'][0]
        preview = {'asset_id': 'aux-preview', 'filename': 'aux-preview.pdf', 'storage_key': 'preview',
                   'media_type': 'application/pdf', 'role': 'document_pdf', 'source_asset_id': 'a0'}
        group['assets'].append(preview)
        self.assertNotIn(preview, self.bundle['assets'])
        repo, records = Mock(), Mock()
        records.read_asset.return_value = None
        with patch.object(TemplateService, '_parts', return_value=(repo, records)), \
             patch('services.workbench.repository.WorkbenchRepository') as workbench, \
             patch('services.template_documents.repository.TemplateDocumentRepository') as templates, \
             patch('services.template_search.storage.TemplateFileStore') as store:
            workbench.return_value.get_file_registration.return_value = None
            templates.return_value.get_source_bundle.return_value = self.bundle
            store.return_value.read.return_value = b'%PDF-preview'
            found, content = TemplateService.read_asset('template', 'aux-preview')
        self.assertEqual(found['asset_id'], 'aux-preview'); self.assertEqual(content, b'%PDF-preview')

    def test_draft_preview_details_include_aux_without_adding_aux_to_source_validation(self):
        group = self.bundle['supplementary']['groups'][0]
        group['assets'].append({'asset_id': 'aux-pdf', 'filename': 'aux.pdf', 'media_type': 'application/pdf',
                                'role': 'document_pdf', 'source_asset_id': 'a0', 'storage_key': 'aux.pdf'})
        group['preview_pages'] = [{'asset_id': 'aux-pdf', 'page': 1, 'preview_asset_id': 'aux-png'}]
        repo = Mock(); repo.get_draft.return_value = {'draft_version': 1, 'document': {}}
        repo.get_source_bundle.return_value = self.bundle
        repo.get_source_snapshot.return_value = self.snapshot
        result = TemplateDocumentService(repository=repo, jobs=Mock(), file_store=Mock()).get_draft('template')
        self.assertIn('aux-pdf', result['asset_urls'])
        self.assertEqual(result['asset_details']['a0']['page_urls'][0]['page'], 1)
        self.assertEqual([a['asset_id'] for a in self.bundle['assets']], ['a1'])


if __name__ == '__main__': unittest.main()
