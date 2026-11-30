"""Preview does not need a database, queue or model, and keeps upload boundaries."""
import base64
import io
import unittest
from unittest.mock import patch
from zipfile import ZipFile
from fastapi import FastAPI
from fastapi.testclient import TestClient
from services.api.routes.template_file_preview_routes import router


class FilePreviewTests(unittest.TestCase):
    def test_docx_preview_is_private_and_invalid_inputs_are_rejected(self):
        app = FastAPI(); app.include_router(router)
        buf = io.BytesIO()
        with ZipFile(buf, 'w') as archive:
            archive.writestr('word/document.xml', '<document>参考卷预览</document>')
        client = TestClient(app)
        def payload(data, name='卷.docx'):
            return {'files': [{'filename': name, 'content_base64': base64.b64encode(data).decode()}]}
        with patch('services.api.routes.template_file_preview_routes.docx_to_pdf', return_value=b'%PDF-preview') as convert:
            response = client.post('/v1/exams/templates/preview-file', json=payload(buf.getvalue()))
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.content, b'%PDF-preview')
            self.assertEqual(response.headers['cache-control'], 'private, no-store')
            self.assertEqual(convert.call_count, 1)
            self.assertEqual(client.post('/v1/exams/templates/preview-file', json=payload(b'not docx')).status_code, 422)
            self.assertEqual(client.post('/v1/exams/templates/preview-file', json=payload(b'x' * (50*1024*1024 + 1))).status_code, 413)
            self.assertEqual(client.post('/v1/exams/templates/preview-file', json={'files': [{'filename': '卷.docx', 'content_base64': '%%%'}]}).status_code, 422)
            self.assertEqual(convert.call_count, 1)
        remote = TestClient(app, client=('203.0.113.10', 123))
        self.assertEqual(remote.post('/v1/exams/templates/preview-file', json=payload(buf.getvalue())).status_code, 403)
