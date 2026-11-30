"""Exact private OCR-to-OOXML joins, with no model or OCR request."""
from io import BytesIO
import unittest
from docx import Document
from PIL import Image
from services.reference_layout.native_manifest import native_source_inventory
from services.workbench.native_parser_images import attach_private_images


class NativeParserImageTests(unittest.TestCase):
    def fixture(self):
        image = BytesIO(); Image.new('RGB', (40, 20), 'white').save(image, format='PNG'); image.seek(0)
        document = Document(); document.add_picture(image)
        output = BytesIO(); document.save(output); source = output.getvalue()
        inventory = native_source_inventory(source)
        paragraph = next(item for item in inventory['paragraphs'] if item['image_relationship_ids'])
        bundle = {'assets': [{'asset_id':'image-1'}], 'segments': [{'kind':'image',
            'paragraph_id':paragraph['paragraph_id'], 'source_id':'file-xml-p1-i1', 'asset_ref':'image-1',
            'text':'拼音 mā 书写格'}]}
        return source, inventory, bundle

    def test_real_image_dimensions_and_existing_ocr_are_private_parser_facts(self):
        source, inventory, bundle = self.fixture()
        joined = attach_private_images(inventory, source, bundle)
        image = joined['paragraphs'][0]['private_images'][0]
        self.assertEqual((image['intrinsic_width_px'],image['intrinsic_height_px']), (40,20))
        self.assertEqual(image['private_ocr_text'],'拼音 mā 书写格')
        self.assertTrue(image['ocr_readable'])
        self.assertEqual(image['asset_ref'],'image-1')
        self.assertNotIn('diagram_kind',image)

    def test_unknown_ocr_remains_unknown_without_visual_guessing(self):
        source, inventory, bundle = self.fixture()
        bundle['segments'][0]['text'] = '原件内嵌图像；保留图像，不补造内容。'
        joined = attach_private_images(inventory, source, bundle)
        self.assertFalse(joined['paragraphs'][0]['private_images'][0]['ocr_readable'])
        self.assertIsNone(joined['paragraphs'][0]['private_images'][0]['private_ocr_text'])

    def test_missing_or_ambiguous_image_source_fails_with_concrete_reason(self):
        source, inventory, bundle = self.fixture()
        bundle['segments'].append(dict(bundle['segments'][0]))
        with self.assertRaisesRegex(ValueError, '多条OCR'):
            attach_private_images(inventory, source, bundle)
        bundle['segments'] = []
        with self.assertRaisesRegex(ValueError, '无法唯一对应'):
            attach_private_images(inventory, source, bundle)

    def test_whole_page_review_source_is_not_an_embedded_image_anchor(self):
        source, inventory, bundle = self.fixture()
        bundle['segments'].append({'kind': 'image', 'paragraph_id': 'file-p1-visual',
            'source_id': 'file-p1-visual', 'asset_ref': 'page-1', 'visual_fallback': True})
        joined = attach_private_images(inventory, source, bundle)
        self.assertEqual(len(joined['paragraphs'][0]['private_images']), 1)

    def test_explicit_anchor_metadata_must_match_the_original(self):
        source, inventory, bundle = self.fixture()
        bundle['segments'][0]['image_ordinal'] = 2
        with self.assertRaisesRegex(ValueError, '序号元数据不一致'):
            attach_private_images(inventory, source, bundle)
        bundle['segments'][0]['image_ordinal'] = 1
        bundle['segments'][0]['image_relationship_id'] = 'wrong-rId'
        with self.assertRaisesRegex(ValueError, '关系元数据不一致'):
            attach_private_images(inventory, source, bundle)

    def test_unknown_nonvisual_image_anchor_still_fails(self):
        source, inventory, bundle = self.fixture()
        bundle['segments'][0]['source_id'] = 'unknown'
        with self.assertRaisesRegex(ValueError, '缺少稳定图片序号'):
            attach_private_images(inventory, source, bundle)
