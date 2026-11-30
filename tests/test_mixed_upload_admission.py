"""The physical upload list keeps its order while purposes/hash/automatic references bind assets."""
import hashlib
import json
import unittest
from unittest.mock import Mock, patch
from services.workbench.uploads import upload_structure
from services.workbench.template_upload_link import lock_workbench_upload, link_workbench_upload
from services.workbench.upload_source_purposes import purpose_digest
from services.api.routes import workbench_routes
from services.workbench.snapshot import _files
from tests.mixed_upload_fixtures import files
from tests.file_reference_fixtures import ReferenceConnection


class MixedUploadAdmissionTests(unittest.TestCase):
    def test_main_at_index_one_and_unmentioned_aux_have_exact_original_assets_and_hash(self):
        items = files()[:2]
        conn = ReferenceConnection()
        store = Mock()
        store.save.side_effect = [{'asset_id': f'a{i}', 'filename': name, 'media_type': 'image/png' if i == 0 else 'application/pdf',
            'sha256': hashlib.sha256(data).hexdigest(), 'storage_key': f'key{i}'} for i, (name, data) in enumerate(items)]
        parse = Mock(); parse.return_value.find_request_key.return_value = None
        parse.new_job.side_effect = lambda template_id, key, digest, version, **kw: {
            'job_id': 'job', 'template_id': template_id, 'request_key': key, 'request_hash': digest,
            'created_at': 'now', **kw}
        captured = {}
        def create(snapshot, draft, job):
            captured['snapshot'] = snapshot
            session = lock_workbench_upload(conn, job, snapshot=snapshot)
            link_workbench_upload(conn, session, snapshot, job)
            return job
        with patch('services.workbench.uploads.TemplateFileStore', return_value=store), \
             patch('services.workbench.uploads.ParseJobRepository', parse), \
             patch('services.workbench.uploads.TemplateDocumentService._empty_document', return_value={}) as draft, \
             patch('services.workbench.uploads.TemplateDocumentRepository') as templates:
            templates.return_value.create_upload.side_effect = create
            job = upload_structure('session-a', 4, items, 'key', '参考卷与范围', structure_upload_indexes=[1])
        snapshot = captured['snapshot']
        self.assertEqual([r['asset_id'] for r in snapshot['file_refs']], ['a0', 'a1'])
        self.assertEqual([r['source_purpose'] for r in snapshot['file_refs']], ['supplementary', 'template'])
        self.assertEqual([r['asset_id'] for r in draft.call_args.args[1]], ['a1'])
        self.assertEqual(job['source_purpose_digest'], purpose_digest(snapshot['file_refs'], job['source_revision']))
        self.assertEqual([r['asset_id'] for r in job['file_references']], ['a0'])
        self.assertEqual(job['file_references'][0]['source_purpose'], 'supplementary')
        request = {'session_id': 'session-a', 'version': 4, 'files': [(name, hashlib.sha256(data).hexdigest()) for name, data in items],
                   'text': '参考卷与范围', 'structure_upload_indexes': [1]}
        self.assertEqual(job['request_hash'], hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest())
        state = json.loads(next(args[0] for sql, args in conn.calls if sql.startswith('UPDATE workbench_sessions')))
        self.assertEqual(state['upload_source_context']['source_purpose_digest'], job['source_purpose_digest'])

    def test_route_preserves_original_index_in_payload_without_mixing_with_reference_ids(self):
        body = workbench_routes.UploadRequest(target_version=4, files=[
            workbench_routes.UploadFile(filename='范围.png', content_base64='aW1n'),
            workbench_routes.UploadFile(filename='参考卷.pdf', content_base64='cGRm')],
            referenced_upload_indexes=[0], structure_upload_indexes=[1])
        with patch.object(workbench_routes, 'upload_structure') as save, \
             patch.object(workbench_routes, '_snapshot', return_value={}):
            workbench_routes.upload_files('s', body, 'k')
        self.assertEqual(save.call_args.kwargs, {'referenced_file_ids': [], 'referenced_upload_indexes': [0],
                                               'structure_upload_indexes': [1]})
        self.assertEqual(save.call_args.args[2], [('范围.png', b'img'), ('参考卷.pdf', b'pdf')])

    def test_aux_original_has_no_main_structure_status_but_can_still_preview(self):
        data = {'session_id': 's', 'state': {'structure': {'template_id': 't'}}, 'files': [
            {'id': 'aux', 'kind': 'original', 'source_purpose': 'supplementary', 'template_id': 't',
             'name': '范围.png', 'media_type': 'image/png', 'status': 'READY', 'structure_status': 'FAILED'},
            {'id': 'main', 'kind': 'original', 'source_purpose': 'template', 'template_id': 't',
             'name': '卷.pdf', 'media_type': 'application/pdf', 'status': 'READY'}]}
        projected = _files(data)
        self.assertNotIn('structure_status', projected[0])
        self.assertIn('preview_url', projected[0])
        self.assertEqual(projected[1]['structure_status'], 'READY')


if __name__ == '__main__': unittest.main()
