from hashlib import sha256
from io import BytesIO
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
from docx import Document
from services.template_documents.input_provenance import save_input_refs
from services.template_search.storage import TemplateFileStore,MEDIA_DOCX
from services.draft_first.input import _reference_docx


class Provenance(TestCase):
    def test_original_rtf_and_converted_docx_are_both_preserved(self):
        raw=b'{\\rtf1\\ansi original document}'
        output=BytesIO();Document().save(output);converted=output.getvalue()
        with TemporaryDirectory() as directory,patch('services.template_documents.input_provenance.converter_identity',return_value='test-converter-v1'):
            store=TemplateFileStore(directory)
            refs=save_input_refs(store,'template',[('source.rtf',raw)],[{'filename':'source.docx','bytes':converted,'media_type':MEDIA_DOCX,'converted_from':'application/rtf'}])
            ref=refs[0]
            self.assertEqual(store.read(ref['original_input_ref']['storage_key']),raw)
            self.assertEqual(store.read(ref['storage_key']),converted)
            self.assertNotEqual(ref['original_sha256'],ref['sha256'])
            self.assertEqual(ref['converter_version'],'test-converter-v1')

    def test_legacy_origin_is_unknown_instead_of_claiming_converted_hash(self):
        raw=b'converted';asset={'role':'original','media_type':MEDIA_DOCX,'storage_key':'source',
            'sha256':sha256(raw).hexdigest(),'converted_from':'application/msword'}
        repository=SimpleNamespace(get_source_revision=lambda _: 'r',get_source_bundle=lambda _:{'assets':[asset]})
        with patch('services.template_documents.repository.TemplateDocumentRepository',return_value=repository),patch('services.template_search.storage.TemplateFileStore.read',return_value=raw):
            data,refs=_reference_docx({'template_id':'t'})
        self.assertEqual(data,raw);self.assertIsNone(refs['original_sha256'])
        self.assertEqual(refs['converted_sha256'],sha256(raw).hexdigest())

    def test_tampered_source_bytes_are_read_failed(self):
        asset={'role':'original','media_type':MEDIA_DOCX,'storage_key':'source','sha256':'0'*64}
        repository=SimpleNamespace(get_source_revision=lambda _: 'r',get_source_bundle=lambda _:{'assets':[asset]})
        with patch('services.template_documents.repository.TemplateDocumentRepository',return_value=repository),patch('services.template_search.storage.TemplateFileStore.read',return_value=b'changed'):
            data,refs=_reference_docx({'template_id':'t'})
        self.assertIsNone(data);self.assertEqual(refs['read_status'],'READ_FAILED')
