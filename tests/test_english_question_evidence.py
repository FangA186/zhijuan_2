import unittest
from unittest.mock import patch

from services.template_search.question_evidence import has_question_content
from services.template_search.structure import parse_structure


class EnglishQuestionEvidenceTests(unittest.TestCase):
    def test_real_english_stems_with_blanks_options_and_tasks(self):
        for lines in [
            ['1. My friend ____ a new bicycle.', 'A. have B. has C. having D. had'],
            ['1. I am ____.'], ['1. I have a ____.'],
            ['1. The boy goes to school by bus.', 'A. True B. False'],
            ['1. Describe your favourite school activity in fifty words.'],
        ]:
            with self.subTest(lines=lines):
                self.assertTrue(has_question_content(lines))
        with patch('services.template_search.structure.DocxTextExtractor.extract_paragraphs', return_value=[
            '合成英语练习', '满分2分', '一、选择题（共1小题，每题2分）',
            '1. My friend ____ a new bicycle.', 'A. have B. has C. having D. had',
        ]):
            result = parse_structure([{'filename': 'fixture.docx', 'media_type': 'application/docx', 'bytes': b'fixture'}])
        self.assertTrue(result['complete'])

    def test_english_outline_empty_options_and_labels_remain_incomplete(self):
        for lines in [['1. Reading comprehension section, 10 points'], ['1. ____', 'A. B. C. D.'],
                      ['1. Grammar summary ____ total marks'], ['A. apple B. bicycle C. school D. garden'],
                      ['1. Multiple choice questions'], ['1. This is an outline ____', 'A. one B. two']]:
            with self.subTest(lines=lines):
                self.assertFalse(has_question_content(lines))
