"""Pending upload references bind the frozen upload list, real saved asset metadata and hash."""
import hashlib
import json
import unittest
from unittest.mock import Mock, patch
from services.workbench.uploads import upload_structure
from services.workbench.template_upload_link import lock_workbench_upload, link_workbench_upload
from services.api.routes import workbench_routes
from tests.file_reference_fixtures import ReferenceConnection


class FileReferenceUploadTests(unittest.TestCase):
    def test_full_upload_maps_second_index_and_persists_real_metadata_under_session_lock(self):
        files = [('图1.png', b'first'), ('图2.png', b'second')]
        prepared = [{'filename': name, 'bytes': data, 'media_type': 'image/png'} for name, data in files]
        conn = ReferenceConnection()
        store = Mock()
        store.save.side_effect = [{'asset_id': f'new-{i}', 'filename': name, 'media_type': 'image/png',
                                   'sha256': hashlib.sha256(data).hexdigest()} for i, (name, data) in enumerate(files)]
        parse = Mock(); parse.return_value.find_request_key.return_value = None
        parse.new_job.side_effect = lambda template_id, key, digest, version, **kw: {
            'job_id': 'job', 'template_id': template_id, 'request_key': key, 'request_hash': digest,
            'created_at': 'now', **kw}
        captured = {}
        def create(snapshot, draft, job):
            captured['snapshot'], captured['job'] = snapshot, job
            session = lock_workbench_upload(conn, job, snapshot=snapshot)
            link_workbench_upload(conn, session, snapshot, job)
            return job
        with patch('services.workbench.uploads.validate_files', return_value=prepared), \
             patch('services.workbench.uploads.TemplateFileStore', return_value=store), \
             patch('services.workbench.uploads.ParseJobRepository', parse), \
             patch('services.workbench.uploads.TemplateDocumentService._empty_document', return_value={}), \
             patch('services.workbench.uploads.TemplateDocumentRepository') as templates:
            templates.return_value.create_upload.side_effect = create
            job = upload_structure('session-a', 4, files, 'key', '@图2.png 分析',
                referenced_file_ids=['asset-a'], referenced_upload_indexes=[1])
        self.assertEqual([r['asset_id'] for r in job['file_references']], ['asset-a', 'new-1'])
        self.assertEqual(job['file_references'][1]['source_sha256'], hashlib.sha256(b'second').hexdigest())
        self.assertEqual(job['file_references'][1]['name'], '图2.png')
        self.assertEqual(job['file_references'][1]['content_status'], 'PENDING_PARSE')
        message = json.loads(next(args[-1] for sql, args in conn.calls if sql.startswith('INSERT INTO workbench_messages')))
        self.assertEqual(len(message['attachments']), 2)
        self.assertEqual(message['file_references'], job['file_references'])
        request = {'session_id': 'session-a', 'version': 4,
            'files': [(name, hashlib.sha256(data).hexdigest()) for name, data in files], 'text': '@图2.png 分析',
            'referenced_file_ids': ['asset-a'], 'referenced_upload_indexes': [1]}
        self.assertEqual(job['request_hash'], hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest())

    def test_route_passes_only_explicit_nonempty_reference_fields_and_old_empty_call_unchanged(self):
        message = workbench_routes.MessageRequest(message_id='k', target_version=4, text='引用', role='teacher',
                                                  referenced_file_ids=['asset-a'])
        with patch.object(workbench_routes, 'WorkbenchRepository') as repo, \
             patch.object(workbench_routes, '_snapshot', return_value={}):
            workbench_routes.send_message('session-a', message, 'k')
        repo.return_value.admit_message.assert_called_once_with('session-a', 4, 'k', '引用', 'teacher',
                                                                referenced_file_ids=['asset-a'])
        upload = workbench_routes.UploadRequest(target_version=4, text='引用',
            files=[workbench_routes.UploadFile(filename='image.png', content_base64='aW1n')],
            referenced_file_ids=['asset-a'], referenced_upload_indexes=[0])
        with patch.object(workbench_routes, 'upload_structure') as save, \
             patch.object(workbench_routes, '_snapshot', return_value={}):
            workbench_routes.upload_files('session-a', upload, 'k')
        save.assert_called_once_with('session-a', 4, [('image.png', b'img')], 'k', '引用',
            referenced_file_ids=['asset-a'], referenced_upload_indexes=[0])


if __name__ == '__main__': unittest.main()
