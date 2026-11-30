"""Prompt hints use exactly the trusted source numbering grammar."""
import unittest

from services.workbench.semantic_selector_contract import selector_contract


class SemanticSelectorNumberingTests(unittest.TestCase):
    def hints(self, text):
        return selector_contract({'source_owner_ids': ['q11'], 'native_source': {
            'paragraphs': [{'paragraph_id': 'xml-p1', 'private_inline_text': [text]}]}})

    def test_prefixed_source_number_has_explicit_owner_hint(self):
        hints = self.hints(' 第 11．请阅读。')
        self.assertEqual(len(hints['source_numbered_parts']), 1)
        self.assertEqual(hints['source_numbered_parts'][0]['source_prefix'], ' 第 11．')
        self.assertFalse(hints['source_forced_roles'])

    def test_decimal_body_does_not_require_a_label_owner(self):
        hints = self.hints('1.25米长的彩带。')
        self.assertFalse(hints['source_numbered_parts'])
        self.assertIsNone(hints['source_forced_roles'][0]['label_owner_id'])

    def test_subquestion_and_main_labels_match_source_prefix(self):
        for text, prefix in [('（2） 请说明。', '（2） '), ('11． 请阅读。', '11． ')]:
            hints = self.hints(text)
            self.assertEqual(hints['source_numbered_parts'][0]['source_prefix'], prefix)


if __name__ == '__main__':
    unittest.main()
