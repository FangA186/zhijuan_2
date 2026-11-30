"""Real Word option labels can have whitespace before the punctuation."""
import unittest
from services.reference_layout.native_selectors import source_option_layout, render_selector


class SpacedOptionLabelTests(unittest.TestCase):
    def test_preserves_exact_source_label_spacing_and_consumes_each_new_option(self):
        selectors = ['q3/option/' + key + '/0' for key in 'ABCD']
        text = 'A ．旧甲     B ．旧乙     C ．旧丙     D ．旧丁'
        consumed = []
        def consume(selector, kind):
            consumed.append((selector, kind))
            return '新' + selector.split('/')[2]
        result = render_selector(text, selectors, consume)
        self.assertEqual(result, 'A ．新A     B ．新B     C ．新C     D ．新D')
        self.assertEqual(consumed, [(s, 'text') for s in selectors])

    def test_spaced_labels_do_not_accept_missing_punctuation_or_ambiguous_spacing(self):
        for text in ['A 甲     B 乙', 'A ．甲 B ．乙', 'A ．甲     C ．乙', 'A\n．甲     B ．乙']:
            with self.assertRaises(ValueError):
                source_option_layout(text, ['q3/option/A/0', 'q3/option/B/0'])


if __name__ == '__main__': unittest.main()
