"""Actual deterministic drawing and hostile primitive rejection; no model or network."""
import copy
from io import BytesIO
import math
import unittest
from unittest.mock import patch
from PIL import Image
from services.scientific_diagrams import validate_spec, validate_shape, canvas_for_ratio
from services.diagram_public_render import render_public_diagram


def scientific():
    return {'kind': 'scientific', 'family': 'apparatus', 'width': 512, 'height': 384,
            'panel_count': 1, 'elements': [
        {'type': 'rect', 'panel': 0, 'box': [40, 80, 160, 300]},
        {'type': 'ellipse', 'panel': 0, 'box': [200, 180, 300, 280]},
        {'type': 'line', 'panel': 0, 'points': [[40, 160], [160, 160]]},
        {'type': 'polyline', 'panel': 0, 'points': [[100, 100], [100, 40], [280, 40], [280, 120]]},
        {'type': 'arrow', 'panel': 0, 'points': [[320, 200], [400, 200]]},
        {'type': 'text', 'panel': 0, 'x': 40, 'y': 320, 'size': 20, 'text': 'NaCl'}]}


class ScientificDiagramTests(unittest.TestCase):
    def test_all_primitives_make_reproducible_png_with_public_alt_and_visible_ink(self):
        data, alt = render_public_diagram(scientific())
        self.assertEqual((data, alt), render_public_diagram(scientific()))
        self.assertTrue(data.startswith(b'\x89PNG\r\n\x1a\n'))
        image = Image.open(BytesIO(data))
        self.assertEqual(image.size, (512, 384))
        self.assertNotEqual(image.getpixel((40, 100)), (255, 255, 255))
        self.assertIn('NaCl', alt)
        self.assertLessEqual(len(alt), 500)

    def test_five_families_and_extreme_supported_ratios_keep_exact_frozen_shape(self):
        for family in ('apparatus', 'particle_model', 'graph', 'chemical_expression', 'illustration'):
            spec = scientific(); spec['family'] = family
            validate_spec(spec)
        for ratio in (.05, .523, 1, 4.392, 20):
            width, height = canvas_for_ratio(ratio)
            self.assertEqual(round(width / height, 3), ratio)
            self.assertTrue(128 <= min(width, height) <= max(width, height) <= 2560)
        with self.assertRaises(ValueError):
            validate_shape({'family': 'apparatus', 'panel_count': 1, 'aspect_ratio': .048})

    def test_executable_source_private_unknown_and_resource_fields_fail_closed(self):
        for extra in ({'url': 'https://invalid'}, {'svg': '<svg/>'}, {'path': '/etc/passwd'},
                      {'private': {'answer': 'x'}}, {'script': 'x'}):
            with self.subTest(extra=extra), self.assertRaises(ValueError): validate_spec({**scientific(), **extra})
        for change in ({'family': 'unknown'}, {'width': True}, {'width': 2561}, {'panel_count': 0},
                       {'elements': []}, {'elements': scientific()['elements']*30}):
            with self.subTest(change=change), self.assertRaises(ValueError): validate_spec({**scientific(), **change})
        for element in [{'type': 'svg', 'panel': 0}, {'type': 'text', 'panel': 0, 'text': '<script/>', 'x': 20, 'y': 20, 'size': 20},
                        {'type': 'line', 'panel': 0, 'points': [[math.nan, 20], [30, 40]]},
                        {'type': 'line', 'panel': 0, 'points': [[20, 20], [20, 20]]},
                        {'type': 'ellipse', 'panel': 0, 'box': [20, 20, 10, 10]}]:
            with self.subTest(element=element), self.assertRaises(ValueError):
                validate_spec({**scientific(), 'elements': [element]})

    def test_ink_overflow_missing_panels_alt_budget_and_glyph_missing_rejected(self):
        spec = scientific(); spec['elements'][-1]['x'] = 490
        with self.assertRaises(ValueError): render_public_diagram(spec)
        spec = scientific(); spec['panel_count'] = 2
        with self.assertRaises(ValueError): validate_spec(spec)
        spec = scientific(); spec['elements'] = [dict(spec['elements'][-1], text='a'*64)]*9
        with self.assertRaises(ValueError): validate_spec(spec)
        with patch('services.diagram_public_render._require_glyphs', side_effect=ValueError('missing glyph')):
            with self.assertRaises(ValueError): render_public_diagram(scientific())

    def test_multiple_panels_must_have_distinct_ink_bounds(self):
        spec = scientific()
        spec['panel_count'] = 2
        spec['elements'] = [
            {'type': 'ellipse', 'panel': 0, 'box': [20, 20, 100, 100]},
            {'type': 'ellipse', 'panel': 1, 'box': [200, 20, 280, 100]}]
        render_public_diagram(spec)
        spec['elements'][1]['box'] = [20, 20, 100, 100]
        with self.assertRaises(ValueError): render_public_diagram(spec)
