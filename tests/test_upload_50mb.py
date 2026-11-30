"""Boundary coverage across JSON models, route decoding and durable storage."""
import base64
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from fastapi import HTTPException
from services.upload_limits import MAX_FILE_BYTES
from services.api.routes.workbench_request_models import UploadRequest
from services.api.routes.workbench_supplementary_routes import SupplementaryFile
from services.api.routes.workbench_routes import upload_files
from services.api.routes.template_search_routes import _decode_files
from services.api.routes.template_file_preview_routes import FilePreviewRequest
from services.template_search.storage import TemplateFileStore, validate_files


class UploadSize(TestCase):
    def test_exact_50mb_survives_transport_and_storage(self):
        raw = b'%PDF-1.4\n' + b' ' * (MAX_FILE_BYTES - 9)
        encoded = base64.b64encode(raw).decode()
        file = {'filename':'boundary.pdf','content_base64':encoded}
        request = UploadRequest(target_version=1,files=[file])
        SupplementaryFile(**file)
        decoded = _decode_files(FilePreviewRequest(files=[file]))
        self.assertEqual(len(validate_files(decoded)[0]['bytes']), MAX_FILE_BYTES)
        with TemporaryDirectory() as root:
            store=TemplateFileStore(root);saved=store.save('size-test',*decoded[0])
            self.assertEqual(len(store.read(saved['storage_key'])),MAX_FILE_BYTES)
        with patch('services.api.routes.workbench_routes.require_background'), \
             patch('services.api.routes.workbench_routes.upload_structure') as admit, \
             patch('services.api.routes.workbench_routes._snapshot',return_value={'ok':True}):
            self.assertEqual(upload_files('test-session',request,'test-key'),{'ok':True})
            self.assertEqual(len(admit.call_args.args[2][0][1]),MAX_FILE_BYTES)

    def test_one_byte_over_50mb_is_rejected(self):
        raw=b'%PDF-1.4\n'+b' '*(MAX_FILE_BYTES-8)
        file={'filename':'over.pdf','content_base64':base64.b64encode(raw).decode()}
        with self.assertRaises(HTTPException):
            _decode_files(FilePreviewRequest(files=[file]))
        with self.assertRaisesRegex(ValueError,'50 MB'):
            validate_files([('over.pdf',raw)])
