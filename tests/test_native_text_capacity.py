"""Author-facing width budget and render-side shrink fallback."""
import unittest

from services.reference_layout.native_text_capacity import fits_box, fits_frame
from services.workbench.pdf_component_fit import fit_style, scaled_style, snap_font

FRAME = {'width_pt': 176, 'height_pt': 19, 'font_size_pt': 11.5, 'line_height_pt': 14}
ROW = {'id': 'c1', 'bbox': {'width': 176, 'height': 19},
       'style': {'font_size_pt': 11.5, 'line_height_pt': 14}}


class CapacityTests(unittest.TestCase):
    def test_short_text_fits_and_long_text_does_not(self):
        self.assertTrue(fits_frame('27.（6分）', FRAME))
        self.assertFalse(fits_frame('27.（6分）公民和青少年怎样依法行动？', FRAME))

    def test_cjk_counts_wider_than_latin_at_equal_character_count(self):
        self.assertFalse(fits_box('阅读理解材料内容', 60, 18, 11.5, 14))
        self.assertTrue(fits_box('Materials', 60, 18, 11.5, 14))

    def test_explicit_newlines_count_as_lines(self):
        self.assertFalse(fits_box('一二三四五六七八九十\n一二三四五六七八九十\n一二三四五六七八九十',
                                  140, 20, 11.5, 14))

    def test_unknown_frame_values_never_block(self):
        self.assertTrue(fits_frame('任意文本', {'width_pt': None, 'height_pt': 10,
                                                'font_size_pt': 10, 'line_height_pt': 12}))


class AuthorContractTests(unittest.TestCase):
    def test_native_requirements_passes_validated_frame(self):
        from services.exam.student_generation_input import native_requirements
        requirement = {'component_path': 'prompt/0', 'type': 'text', 'source_container': 'inline',
                       'capacity_policy': 'preserve_container_no_truncation', 'role': 'question_stem',
                       'max_characters': 20,
                       'native_text_frame': {'width_pt': 176, 'height_pt': 19,
                                             'font_size_pt': 11.5, 'line_height_pt': 14}}
        result = native_requirements([requirement])[0]
        self.assertEqual(result['native_text_frame']['font_size_pt'], 11.5)

    def test_native_requirements_rejects_broken_frame(self):
        from services.exam.student_generation_input import native_requirements
        base = {'component_path': 'prompt/0', 'type': 'text', 'source_container': 'inline',
                'capacity_policy': 'preserve_container_no_truncation', 'role': 'question_stem'}
        for frame in ({'width_pt': 100, 'height_pt': 10, 'font_size_pt': 10},
                      {'width_pt': 0, 'height_pt': 10, 'font_size_pt': 10, 'line_height_pt': 12}):
            with self.assertRaisesRegex(ValueError, 'NATIVE_TEXT_FRAME_INVALID'):
                native_requirements([{**base, 'native_text_frame': frame}])


class FitTests(unittest.TestCase):
    def test_long_text_gets_a_visible_scale(self):
        scale = fit_style('27.（6分）公民和青少年怎样依法行动？', ROW)
        self.assertIsNotNone(scale)
        self.assertLessEqual(scale, 0.98)
        self.assertGreaterEqual(scale, 0.8)

    def test_short_text_is_not_shrunk(self):
        self.assertIsNone(fit_style('27.（6分）', ROW))

    def test_impossible_text_is_left_to_the_gate(self):
        self.assertIsNone(fit_style('长' * 400, ROW))

    def test_scaled_style_snaps_font_to_half_points(self):
        style = scaled_style(ROW, 0.87)['style']
        self.assertEqual(style['font_size_pt'], round(11.5 * 0.87 * 2) / 2)
        self.assertEqual(snap_font(11.49), 11.5)


if __name__ == '__main__':
    unittest.main()
