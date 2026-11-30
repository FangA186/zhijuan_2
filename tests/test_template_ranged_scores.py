import unittest
from unittest.mock import patch
from services.template_search.structure import parse_structure


class TemplateRangedScoresTests(unittest.TestCase):
    def parse(self, header, first='1. 请解释第一种现象。', second='2. 请说明第二种原因。'):
        with patch('services.template_search.structure.DocxTextExtractor.extract_paragraphs',
                   return_value=['合成完整练习', header, first, second]):
            return parse_structure([{'filename': 'fixture.docx', 'media_type': 'application/docx', 'bytes': b'x'}])

    def test_first_band_score_is_never_applied_to_the_whole_section(self):
        for header in ['一、简答题（共2题，第1题每题2分，第2题每题3分）',
                       '一、简答题（共2题，前1题每题2分，其余3分）']:
            result = self.parse(header)
            section = result['structure']['sections'][0]
            self.assertIsNone(section['item_scores_x100'])
            self.assertIsNone(section['scores_source'])
            self.assertIn('SECTION_SCORES_UNKNOWN', [r['code'] for r in result['review_items']])

    def test_explicit_item_scores_and_global_uniform_scores_remain_supported(self):
        ranged = self.parse('一、简答题（共2题，第1题每题2分，第2题每题3分）',
                            '1. （满分2分）请解释第一种现象。', '2. （满分3分）请说明第二种原因。')
        self.assertEqual(ranged['structure']['sections'][0]['item_scores_x100'], [200, 300])
        uniform = self.parse('一、简答题（共2题，每题3分）')
        self.assertEqual(uniform['structure']['sections'][0]['item_scores_x100'], [300, 300])
