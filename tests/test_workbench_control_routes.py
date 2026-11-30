from unittest.mock import patch
from fastapi import FastAPI
from fastapi.testclient import TestClient
from tests.workbench_control_fixture import ControlFixture
from services.api.routes import workbench_control_routes as routes


class ControlRoutesTests(ControlFixture):
    def test_changed_original_bytes_cannot_be_reused_under_old_asset_identity(self):
        from services.workbench.input_revision import read_original
        with patch('services.template_search.service.TemplateService.read_asset', return_value=({'sha256': '0' * 64}, b'changed')):
            with self.assertRaisesRegex(ValueError, 'SHA'):
                read_original({'id': 'a', 'template_id': 't', 'status': 'READY', 'name': 'x.docx'})

    def client(self, remote=False):
        app = FastAPI(); app.include_router(routes.router)
        return TestClient(app, client=('203.0.113.12', 1234) if remote else ('testclient', 1234))

    def test_strict_schema_and_local_teacher(self):
        client = self.client()
        path = '/v1/workbench/sessions/' + self.sid + '/input-revisions'
        headers = {'If-Match': '1', 'Idempotency-Key': 'key'}
        for body in [{**self.payload(), 'role': 'admin'}, {**self.payload(), 'files': [{'id': 'a', 'purpose': 'other'}]}]:
            self.assertEqual(client.post(path, json=body, headers=headers).status_code, 422)
        self.assertEqual(self.client(True).post(path, json=self.payload(), headers=headers).status_code, 403)
        self.assertEqual(client.post(path + '/apply', json={'revision_id': 'x', 'authorize_model': False}, headers=headers).status_code, 422)

    def test_real_database_interrupt_route_and_stale_rejection(self):
        path = '/v1/workbench/sessions/' + self.sid + '/interrupt'
        with patch.object(routes, 'ControlRepository', return_value=self.control), \
             patch.object(routes, 'snapshot', side_effect=lambda sid: {'version': self.repo.get(sid)['version']}):
            result = self.client().post(path, headers={'If-Match': '1', 'Idempotency-Key': 'stop'})
            self.assertEqual(result.status_code, 200)
            self.assertEqual(result.json()['version'], 2)
            self.assertEqual(self.jobs.get_by_job_id(self.jid)['status'], 'CANCELLED')
            self.assertEqual(self.client().post(path, headers={'If-Match': '1', 'Idempotency-Key': 'other'}).status_code, 409)

    def test_reparse_uses_saved_revision_only_and_retains_original_files(self):
        from services.workbench.input_revision import apply_revision
        import json
        self.seed('CANCELLED')
        file = {'id': 'asset', 'kind': 'original', 'name': 'reference.docx', 'status': 'READY', 'template_id': 't'}
        revision = self.payload(files=[{'id': 'asset', 'purpose': 'template', 'material_text': ''}])
        revision.update(id='revision', status='DRAFT')
        with self.db.connect() as conn:
            conn.execute("INSERT INTO workbench_files(file_id,session_id,kind,file) VALUES('asset',%s,'original',%s::jsonb)",
                (self.sid, json.dumps(file)))
            conn.execute('UPDATE workbench_sessions SET snapshot=jsonb_set(snapshot,\'{input_revision}\',%s::jsonb) WHERE session_id=%s',
                (json.dumps(revision), self.sid))
        import hashlib
        with patch('services.template_search.service.TemplateService.read_asset',
                   return_value=({'sha256': hashlib.sha256(b'original bytes').hexdigest()}, b'original bytes')), \
             patch('services.workbench.uploads.upload_structure') as upload:
            apply_revision(self.sid, 1, 'revision', 'new-call', repository=self.repo)
        args, kwargs = upload.call_args
        self.assertEqual(args[2], [('reference.docx', b'original bytes')])
        self.assertEqual(args[4], '新的命题要求')
        self.assertEqual(kwargs['structure_upload_indexes'], [0])
        self.assertEqual(self.repo.get(self.sid)['files'][0], file)
