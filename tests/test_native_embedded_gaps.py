import unittest
from services.reference_layout.native_embedded_gaps import source_gap_layout, render_gaps
from services.reference_layout.native_selectors import render_selector


class EmbeddedGapTests(unittest.TestCase):
    def test_numbered_gap_preserves_exact_marker_and_new_passage(self):
        selectors=['material/prompt/0','q32/prompt/0','material/prompt/1']
        text='Original words    32    after.'
        pieces=source_gap_layout(text,selectors)
        self.assertEqual(pieces[1]['number'],'32')
        values=dict(zip(selectors,['Fresh passage','____','new ending.']))
        output=render_selector(text,selectors,lambda s,k:values[s])
        self.assertEqual(output,'Fresh passage    32    new ending.')
        self.assertNotIn('Original',output)

    def test_blank_cannot_hide_new_prose(self):
        selectors=['material/prompt/0','q32/prompt/0']
        with self.assertRaisesRegex(ValueError,'PUBLIC_CONTENT_INVALID'):
            render_gaps('Original    32    ',selectors,lambda s,k:'secret prose')

    def test_bad_gap_shape_rejected_and_circled_layout_unchanged(self):
        with self.assertRaisesRegex(ValueError,'SHAPE_INVALID'):
            source_gap_layout('A    32    B    33    C',['m/prompt/0','q32/prompt/0'])
        self.assertIsNone(source_gap_layout('①第一题②第二题',['q1/prompt/0','q2/prompt/0']))
