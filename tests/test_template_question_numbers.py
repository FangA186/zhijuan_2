import unittest
from services.exam.template_parser import RuleTemplateParser
from services.exam.template_parser_sections import _collect_sections


class TemplateQuestionNumberTests(unittest.TestCase):
    def test_decimals_formula_lines_and_year_footers_are_not_questions(self):
        lines = ['一、填空题（共2小题，每题4分）', '1. 已知正数，请求出结果。',
                 '1000.25', '2 x + 3', '2024 年上海考试', '3  第3页，共4页',
                 '2、求下列代数式的值。']
        section = _collect_sections(lines, RuleTemplateParser)[0]
        self.assertEqual([q['num'] for q in section['questions']], [1, 2])
        self.assertIn('1000.25', section['questions'][0]['body_lines'])
        for line in ['2.03', '3．14', '2024. 年份', '2 x + 3', '1 未核实编号']:
            self.assertIsNone(RuleTemplateParser.QUESTION_NUM_REGEX.match(line))

    def test_explicit_repeated_numbers_remain_visible_for_completeness_rejection(self):
        lines = ['一、填空题（共2小题，每题4分）', '1. 请计算第一题。', '1．请计算重复编号题。']
        section = _collect_sections(lines, RuleTemplateParser)[0]
        self.assertEqual([q['num'] for q in section['questions']], [1, 1])
