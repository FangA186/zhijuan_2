"""VML/OLE preview relationships retain their exact original occurrence identity."""
import hashlib
import io
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import xml.etree.ElementTree as ET
import zipfile

from services.template_documents.source_docx import _own_images, docx_segments
from tests.test_source_vector import wmf, png

NAMESPACES = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
    'xmlns:v="urn:schemas-microsoft-com:vml" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def package(target='media/preview.wmf', external=False):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as archive:
        archive.writestr('word/document.xml', f'<w:document {NAMESPACES}><w:body><w:p>'
            '<w:r><w:pict><v:shape><v:imagedata r:id="preview"/></v:shape></w:pict></w:r>'
            '<w:r><a:blip r:embed="preview"/></w:r></w:p></w:body></w:document>')
        archive.writestr('word/_rels/document.xml.rels', '<Relationships>'
            f'<Relationship Id="preview" Target="{target}" '
            f'TargetMode="{"External" if external else "Internal"}"/></Relationships>')
        archive.writestr('word/media/preview.wmf', wmf())
    return buffer.getvalue()


class VmlTests(unittest.TestCase):
    def parse(self, data, converter=None):
        store = SimpleNamespace(save=lambda *args: {'asset_id': 'saved', 'storage_key': 'saved'})
        with patch('services.template_documents.source_docx.PdfReader',
                   return_value=SimpleNamespace(pages=[SimpleNamespace(extract_text=lambda: '')])), \
             patch('services.template_documents.source_docx.vector_png',
                   side_effect=converter, return_value=png()), \
             patch('services.template_documents.source_docx.ocr_image', return_value=''):
            return docx_segments(data, b'pdf', {'asset_id': 'original', 'sha256': 'source-sha'},
                                 {'asset_id': 'pdf'}, [], [], 'template', store, 'f1', 999999999)

    def test_vml_and_drawingml_occurrences_keep_order_and_provenance(self):
        rows, assets, errors = self.parse(package())
        self.assertEqual(errors, [])
        self.assertEqual(len(rows), 2)
        self.assertEqual([r['image_ordinal'] for r in rows], [1, 2])
        self.assertEqual(rows[0]['anchor_mode'], 'legacy_vml')
        for row in rows:
            self.assertEqual(row['paragraph_id'], 'xml-p1')
            self.assertEqual(row['image_relationship_id'], 'preview')
            self.assertEqual(row['source_image_sha256'], hashlib.sha256(wmf()).hexdigest())
            self.assertEqual(row['source_original_sha256'], 'source-sha')

    def test_external_and_path_escape_never_read_image(self):
        for target, external in [('media/preview.wmf', True), ('../../secret', False)]:
            rows, assets, errors = self.parse(package(target, external))
            self.assertEqual(rows, [])
            self.assertEqual(len(errors), 2)

    def test_converter_failure_remains_blocking(self):
        rows, assets, errors = self.parse(package(), RuntimeError('conversion failed'))
        self.assertEqual(rows, [])
        self.assertEqual(len(errors), 2)
        self.assertTrue(all(e['code'] == 'DOCX_IMAGE_UNSUPPORTED' for e in errors))

    def test_alternate_representations_count_once_but_reuse_counts_twice(self):
        ns = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
        alternate = ('<mc:AlternateContent><mc:Choice Requires="a">'
            '<a:blip r:embed="same"/></mc:Choice><mc:Fallback>'
            '<v:imagedata r:id="same"/></mc:Fallback></mc:AlternateContent>')
        root = ET.fromstring(f'<w:p {NAMESPACES} {ns}>{alternate}{alternate}</w:p>')
        self.assertEqual(_own_images(root), [('same', 'unknown'), ('same', 'unknown')])

    def test_unsupported_choice_uses_visual_fallback(self):
        ns = 'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
        root = ET.fromstring(f'<w:p {NAMESPACES} {ns}><mc:AlternateContent>'
            '<mc:Choice Requires="a"><w:r/></mc:Choice>'
            '<mc:Fallback><v:imagedata r:id="fallback"/></mc:Fallback>'
            '</mc:AlternateContent></w:p>')
        self.assertEqual(_own_images(root), [('fallback', 'legacy_vml')])

    def test_nested_paragraph_does_not_duplicate_preview(self):
        root = ET.fromstring(f'<w:p {NAMESPACES}><w:p><v:imagedata r:id="nested"/></w:p></w:p>')
        self.assertEqual(_own_images(root), [])
