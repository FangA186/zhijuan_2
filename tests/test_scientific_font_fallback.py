"""Chemical subscripts must be rendered, never silently omitted or replaced by tofu."""
import unittest
from services.diagram_public_render import _font, _require_glyphs
from services.scientific_diagrams_render import render_scientific


class ScientificFontFallbackTests(unittest.TestCase):
    def test_chemical_subscripts_superscripts_and_chinese_share_a_supported_font(self):
        text = 'H₂O CO₂ 二氧化碳 Na⁺ SO₄²⁻'
        _require_glyphs(_font(24, text), text)
        image, _ = render_scientific({'kind': 'scientific', 'family': 'chemical_expression',
            'width': 640, 'height': 160, 'panel_count': 1,
            'elements': [{'type': 'text', 'panel': 0, 'x': 20, 'y': 20, 'size': 24, 'text': text}]})
        self.assertTrue(image.startswith(b'\x89PNG\r\n\x1a\n'))

    def test_unassigned_character_stays_rejected(self):
        with self.assertRaises(ValueError): _font(24, chr(0x10FFFF))


if __name__ == '__main__': unittest.main()
