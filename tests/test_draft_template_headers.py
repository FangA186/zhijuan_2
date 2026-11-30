"""Safe native header geometry: retain sealing/student fields, reject private objects."""
from io import BytesIO
from zipfile import ZipFile
from unittest import TestCase
from lxml import etree as ET
from services.draft_first.template_headers import rebuild_frame_header
from services.reference_layout.native_model import NS


class Headers(TestCase):
    def source(self):
        with ZipFile('acceptance-runs/draft-reference-layout-independent-20261101/reference.docx') as z:
            return ET.fromstring(z.read('word/header2.xml'))

    def test_real_header_preserves_geometry_and_public_labels_without_images(self):
        before=self.source();after=rebuild_frame_header(before)
        self.assertEqual(len(after.xpath('//*[local-name()="anchor"]')),len(before.xpath('//*[local-name()="anchor"]')))
        text=''.join(after.xpath('.//w:t/text()',namespaces=NS))
        self.assertIn('姓名',text);self.assertIn('班级',text);self.assertIn('学号',text)
        self.assertFalse(after.xpath('//*[local-name()="blip"]'))
        self.assertFalse(after.xpath('//*[local-name()="Fallback"]'))

    def test_unknown_or_answer_text_is_never_retained(self):
        root=self.source();root.find('.//w:t',NS).text='参考答案：A'
        with self.assertRaisesRegex(ValueError,'未证明'):
            rebuild_frame_header(root)

    def test_custom_or_picture_shapes_are_rejected(self):
        root=self.source();shape=root.xpath('//*[local-name()="prstGeom"]')[0];shape.set('prst','star5')
        with self.assertRaisesRegex(ValueError,'直线/矩形'):
            rebuild_frame_header(root)
