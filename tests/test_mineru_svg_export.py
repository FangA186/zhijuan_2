import io
import json
from pathlib import Path
import tempfile
import unittest
from PIL import Image
from services.template_documents.mineru.svg_export import normalize_svg_assets, validate_svg


class MinerUSvgTests(unittest.TestCase):
    def test_svg_dimensions_and_internal_references(self):
        self.assertEqual(validate_svg(b'<svg width="20" height="10" xmlns="http://www.w3.org/2000/svg"><defs><path id="p" d="M0 0L4 4"/></defs><use href="#p"/></svg>'), [40, 20])

    def test_script_external_resource_entity_css_and_oversize_rejected(self):
        cases = [
            '<script>alert(1)</script>', '<foreignObject/>',
            '<image href="file:///etc/passwd"/>', '<image href="https://example.com/a.png"/>',
            '<style>@import "https://example.com/font.css";</style>',
            '<path style="fill:url(https://example.com/a.svg)"/>', '<text onload="alert(1)"/>',
            '<path style="fill:u\\72l(https://example.com/a)"/>',
        ]
        for body in cases:
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, 'MINERU_IMAGE_INVALID'):
                validate_svg(f'<svg width="20" height="10">{body}</svg>'.encode())
        for raw in [b'<!DOCTYPE svg><svg width="20" height="10"/>', b'<svg width="20000" height="20000"/>',
                    b'<?xml-stylesheet href="file:///etc/private"?><svg width="20" height="10"/>']:
            with self.assertRaisesRegex(ValueError, 'MINERU_IMAGE_INVALID'):
                validate_svg(raw)

    def test_render_and_rewrite_every_reference_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp);(root / 'images').mkdir()
            (root / 'images/a.svg').write_text('<svg width="20" height="10"><text x="1" y="8">x</text></svg>')
            manifest = root / 'middle_json.json'
            manifest.write_text(json.dumps({'pages': [{'blocks': [{'image_path': 'images/a.svg'}, {'content': [{'image_path': 'images/a.svg'}]}]}]}))
            calls = []
            def render(**kwargs):
                calls.append(kwargs);out = io.BytesIO();Image.new('RGBA', (kwargs['width'], kwargs['height']), 'black').save(out, 'PNG');return out.getvalue()
            self.assertEqual(normalize_svg_assets(root, render), 1)
            self.assertEqual(len(calls), 1)
            data = json.loads(manifest.read_text());blocks = data['pages'][0]['blocks']
            self.assertEqual(blocks[0]['image_path'], blocks[1]['content'][0]['image_path'])
            self.assertTrue((root / blocks[0]['image_path']).is_file())
            self.assertTrue((root / 'images/a.svg').is_file())
            self.assertEqual(data['vector_images_converted'], 1)

    def test_export_cannot_read_outside_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp);export = root / 'export';export.mkdir()
            (root / 'private.svg').write_text('<svg width="1" height="1"/>')
            (export / 'middle_json.json').write_text(json.dumps({'image_path': '../private.svg'}))
            with self.assertRaisesRegex(ValueError, 'MINERU_IMAGE_INVALID'):
                normalize_svg_assets(export, lambda **kw: b'')
