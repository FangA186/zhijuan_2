"""Exact grids union covered rows and reject holes, ambiguous or escaping glyphs."""
from unittest import TestCase
from unittest.mock import patch
from itertools import permutations
from services.reference_layout.native_linebox_grid import grid_lineboxes
from services.reference_layout.native_linebox_ink import check_glyph_frames


class GridTests(TestCase):
    def test_overlapping_rectangles_union_rows_without_double_count(self):
        result = grid_lineboxes([(0, 18, 100, 54), (0, 0, 100, 36)], 18)
        self.assertEqual(result['line_count'], 3)
        self.assertEqual(result['linebox_height_pt'], 54)
        reordered = grid_lineboxes([(0, 0, 100, 36), (0, 18, 100, 54)], 18)
        self.assertEqual(reordered['linebox_height_pt'], 54)
        rects = [(0, 36, 100, 54), (0, 0, 100, 36), (0, 18, 100, 54)]
        canonical = grid_lineboxes(rects, 18)
        for order in permutations(rects): self.assertEqual(grid_lineboxes(order, 18), canonical)

    def test_holes_phase_drift_fractional_heights_and_unknown_grid_are_unsupported(self):
        for rects, height, reason in [
            ([(0, 36, 100, 54), (0, 0, 100, 18)], 18, 'EXACT_LINE_GRID_HAS_MISSING_ROWS'),
            ([(0, 36, 100, 54), (0, 17, 100, 35)], 18, 'RECTANGLE_OFF_EXACT_LINE_GRID'),
            ([(0, 0, 100, 19)], 18, 'RECTANGLE_OFF_EXACT_LINE_GRID'),
            ([(0, 0, 100, 18)], None, 'EXACT_LINE_HEIGHT_UNAVAILABLE')]:
            self.assertEqual(grid_lineboxes(rects, height)['reason'], reason)

    def test_glyph_bbox_cannot_escape_its_anchored_grid_even_with_tidy_uri_rectangles(self):
        class Text:
            def __init__(self, box): self.box = box
            def count_chars(self): return 1
            def get_text_range(self, *_): return 'a'
            def get_charbox(self, *_): return self.box
            def close(self): pass
        class Page:
            def __init__(self, box): self.box = box
            def get_textpage(self): return Text(self.box)
            def close(self): pass
        class Document:
            def __init__(self, box): self.box = box
            def __getitem__(self, _): return Page(self.box)
            def close(self): pass
        for box, reason in [((1, 1, 10, 17), None), ((1, 1, 10, 20), 'GLYPH_OUTSIDE_EXACT_LINE_GRID'),
                            ((1, 20, 10, 25), 'UNANCHORED_NEARBY_GLYPH')]:
            frames = {'xml-p1': {'rectangles': [[0, 0, 100, 18]], 'line_height_pt': 18}}
            with patch('services.reference_layout.native_linebox_ink.pdfium.PdfDocument', return_value=Document(box)):
                result = check_glyph_frames(b'fixture', {'xml-p1': [(0, 0, (0, 0, 100, 18))]}, frames)
            self.assertEqual(result['xml-p1'].get('reason'), reason)
