"""Vector previews never execute source objects or bypass conversion limits."""
import io
import struct
import time
import unittest
from unittest.mock import patch
import zipfile

from PIL import Image
from services.template_documents.source_vector import _extent, _wrapper, vector_kind, vector_png


def wmf():
    data = bytearray(40)
    data[:4] = b'\xd7\xcd\xc6\x9a'
    struct.pack_into('<hhhhH', data, 6, 0, 0, 200, 100, 100)
    return bytes(data)


def png():
    output = io.BytesIO()
    Image.new('RGB', (20, 10), 'white').save(output, 'PNG')
    return output.getvalue()


class VectorTests(unittest.TestCase):
    def test_wrapper_only_contains_inert_single_preview(self):
        raw = wmf()
        with zipfile.ZipFile(io.BytesIO(_wrapper(raw, 'wmf', 144, 72))) as archive:
            self.assertEqual(len(archive.namelist()), 5)
            self.assertEqual(archive.read('word/media/preview.wmf'), raw)
            xml = archive.read('word/document.xml')
            self.assertNotIn(b'OLEObject', xml)
            self.assertNotIn(b'instrText', xml)
            self.assertNotIn(b'TargetMode', archive.read('word/_rels/document.xml.rels'))

    def test_bounded_conversion_uses_deadline(self):
        from types import SimpleNamespace
        with patch('services.template_documents.source_vector.docx_to_pdf', return_value=b'pdf') as convert, \
             patch('services.template_documents.source_vector.PdfReader',
                   return_value=SimpleNamespace(pages=[1])), \
             patch('services.template_documents.source_vector.render_pdf_page', return_value=png()):
            self.assertEqual(vector_png(wmf(), time.monotonic()+5), png())
            self.assertLessEqual(convert.call_args.kwargs['timeout_seconds'], 5)

    def test_expired_deadline_never_launches_converter(self):
        with patch('services.template_documents.source_vector.docx_to_pdf') as convert:
            with self.assertRaises(TimeoutError):
                vector_png(wmf(), time.monotonic()-1)
            convert.assert_not_called()

    def test_bad_size_extent_and_format_rejected(self):
        for raw in (b'bad', wmf()[:22], wmf()+b'x'*(4*1024*1024)):
            with self.assertRaises(ValueError):
                _extent(raw, vector_kind(raw))
        raw = bytearray(wmf())
        struct.pack_into('<H', raw, 14, 0)
        with self.assertRaises(ValueError):
            _extent(raw, 'wmf')
        struct.pack_into('<hhhhH', raw, 6, 0, 0, 30000, 30000, 1)
        with self.assertRaises(ValueError):
            _extent(raw, 'wmf')

    def test_emf_extent_and_size_are_verified(self):
        raw = bytearray(88)
        struct.pack_into('<I', raw, 0, 1)
        raw[40:44] = b' EMF'
        struct.pack_into('<I', raw, 48, len(raw))
        struct.pack_into('<iiii', raw, 24, 0, 0, 2540, 1270)
        self.assertEqual(vector_kind(raw), 'emf')
        self.assertEqual(_extent(raw, 'emf'), (72, 36))
        with self.assertRaises(ValueError):
            _extent(raw+b'x', 'emf')

    def test_multiple_output_pages_fail_closed(self):
        from types import SimpleNamespace
        with patch('services.template_documents.source_vector.docx_to_pdf', return_value=b'pdf'), \
             patch('services.template_documents.source_vector.PdfReader',
                   return_value=SimpleNamespace(pages=[1, 2])), \
             patch('services.template_documents.source_vector.render_pdf_page') as render:
            with self.assertRaises(ValueError):
                vector_png(wmf(), time.monotonic()+5)
            render.assert_not_called()
