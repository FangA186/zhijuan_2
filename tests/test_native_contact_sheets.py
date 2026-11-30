import base64
from io import BytesIO
import unittest
from unittest.mock import patch

from PIL import Image
from services.workbench.native_contact_sheets import build_contact_sheets


class ContactSheetsTest(unittest.TestCase):
    def image(self, pid, rid, size, color):
        return {'paragraph_id': pid, 'relationship_id': rid, 'sha256': 'a' * 64,
                'picture': Image.new('RGBA', size, color)}

    def test_all_occurrences_lossless_and_labelled(self):
        source = [self.image('xml-p1', 'rId1', (80, 90), 'red'),
                  self.image('xml-p2', 'rId1', (100, 95), 'blue')]
        with patch('services.workbench.native_contact_sheets.source_images', return_value=source):
            sheets, proof = build_contact_sheets(b'source')
        self.assertEqual(proof['source_image_count'], 2)
        self.assertEqual(len(sheets), 1)
        self.assertFalse(proof['downsampled'])
        self.assertFalse(proof['cropped'])
        with Image.open(BytesIO(base64.b64decode(sheets[0]['data_base64']))) as output:
            for original, tile in zip(source, proof['tiles'], strict=True):
                self.assertEqual(output.crop(tile['bbox_px']).tobytes(), original['picture'].tobytes())
        self.assertEqual({t['paragraph_id'] for t in proof['tiles']}, {'xml-p1', 'xml-p2'})

    def test_transparency_is_preserved_inside_tile(self):
        source = [self.image('xml-p1', 'rId1', (20, 20), (10, 20, 30, 80))]
        with patch('services.workbench.native_contact_sheets.source_images', return_value=source):
            sheets, proof = build_contact_sheets(b'source')
        with Image.open(BytesIO(base64.b64decode(sheets[0]['data_base64']))) as result:
            self.assertEqual(result.crop(proof['tiles'][0]['bbox_px']).tobytes(), source[0]['picture'].tobytes())

    def test_images_never_scaled_to_fit(self):
        source = [self.image('xml-p1', 'rId1', (5000, 50), 'red')]
        with patch('services.workbench.native_contact_sheets.source_images', return_value=source):
            with self.assertRaisesRegex(ValueError, 'SINGLE_IMAGE_TOO_LARGE'):
                build_contact_sheets(b'source')

    def test_transport_limits_not_relaxed(self):
        source = [self.image('xml-p' + str(i), 'rId1', (4000, 2200), 'red') for i in range(13)]
        with patch('services.workbench.native_contact_sheets.source_images', return_value=source):
            with self.assertRaisesRegex(ValueError, 'TRANSPORT_CAPACITY_EXCEEDED'):
                build_contact_sheets(b'source')
