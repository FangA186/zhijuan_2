"""A Word floating anchor is not proof that a figure belongs to its paragraph's question."""
import unittest
import xml.etree.ElementTree as ET

from services.template_documents.source_docx import _own_images
from services.template_documents.source_review import add_visual_review


class ImagePlacementTests(unittest.TestCase):
    def test_each_picture_keeps_its_physical_inline_or_floating_mode(self):
        paragraph = ET.fromstring('<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
            'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
            'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
            'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">'
            '<wp:inline><a:blip r:embed="r1"/></wp:inline>'
            '<wp:anchor><a:blip r:embed="r2"/></wp:anchor></w:p>')
        self.assertEqual(_own_images(paragraph), [('r1', 'inline'), ('r2', 'floating')])

    def test_public_floating_and_legacy_unknown_images_require_review_but_private_answers_stay_private(self):
        sources = [{'source_id': sid, 'kind': 'image', **({'anchor_mode': mode} if mode else {})}
                   for sid, mode in [('a', 'floating'), ('b', 'inline'), ('c', None), ('d', 'floating')]]
        payload = {'document': {'source_handling': [{'source_id': s['source_id'],
            'node_id': 'question1', 'disposition': 'answer' if s['source_id'] == 'd' else 'document'} for s in sources],
            'unresolved': []}, 'answers': [], 'unclassified': []}
        result = add_visual_review(payload, sources)
        self.assertEqual([item['source_ids'] for item in result['document']['unresolved']], [['a'], ['c']])
        self.assertTrue(all(item['kind'] == 'manual_review' for item in result['document']['unresolved']))
        self.assertEqual(result['document']['source_handling'], payload['document']['source_handling'])
        self.assertFalse(payload['document']['unresolved'])


if __name__ == '__main__':
    unittest.main()
