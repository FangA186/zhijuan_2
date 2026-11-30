import unittest
from unittest.mock import patch

from services.template_search.structure import parse_structure


class PreviewRestrictionTests(unittest.TestCase):
    def parse(self, notice):
        lines = ['合成完整练习卷', '满分10分', notice, '一、简答题（共2小题，每题5分）',
                 '1. 根据材料分析作者的态度。', '2. 说明这段材料的主要观点。']
        with patch('services.template_search.structure.DocxTextExtractor.extract_paragraphs', return_value=lines):
            return parse_structure([{'filename': 'fixture.docx', 'media_type': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'bytes': b'fixture'}])

    def test_explicit_partial_or_locked_paper_is_never_complete(self):
        for notice in ['仅展示前1页，剩余试题需付费查看完整试卷。', '只提供部分题目。',
                       '剩余题目需要购买后查看。', '请登录查看完整试卷。']:
            with self.subTest(notice=notice):
                result = self.parse(notice)
                self.assertFalse(result['complete'])
                self.assertFalse(result['completeness_evidence']['source_complete'])
                self.assertTrue(any(item['blocking'] for item in result['review_items']))

    def test_full_preview_or_free_paper_notice_does_not_mean_partial(self):
        for notice in ['仅供预览（本文件展示完整试卷）', '无需付费查看完整试卷', '完整题面；参考解析另行付费']:
            with self.subTest(notice=notice):
                self.assertTrue(self.parse(notice)['complete'])


if __name__ == '__main__':
    unittest.main()
