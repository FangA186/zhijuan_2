import unittest
from copy import deepcopy
from unittest.mock import patch

from services.regions import DATA_VERSION
from services.exam.template_parser import RuleTemplateParser
from services.exam.template_parser_sections import _collect_sections
from services.template_search.structure import _question_paragraphs
from services.template_search.structure import parse_structure
from services.template_search.confirmations import TemplateConfirmations, TemplateUnconfirmable


class TemplateParserBoundaryTests(unittest.TestCase):
    def test_language_expression_is_a_short_answer_section(self):
        lines = ["六、选择题（共1小题）", "19. 合成选择题？", "七、语言表达（共1小题）", "20. 合成表达题？"]
        parsed = RuleTemplateParser.parse(lines)
        self.assertEqual([item["question_type"] for item in parsed["sections"]],
                         ["single_choice", "short_answer"])
        self.assertEqual(parsed["sections"][1]["count"], 1)

    def test_unnumbered_language_expression_alt_heading_is_short_answer(self):
        for heading in ("语言表达", "语言表达题"):
            with self.subTest(heading=heading):
                raw = _collect_sections([heading, "20. 合成表达题？"], RuleTemplateParser)
                self.assertEqual(raw[0]["kind"], "short_answer")
                self.assertEqual(raw[0]["questions"][0]["num"], 20)

    def test_page_ten_answer_title_ends_legacy_and_search_structure_parsing(self):
        lines = ["七、语言表达（共1小题）", "20. 合成表达题？", "答案解析部分",
                 "八、材料作文（共1小题）", "23. synthetic answer-page placeholder"]
        parsed = RuleTemplateParser.parse(lines)
        structure_input = _question_paragraphs(lines)
        sections = _collect_sections(structure_input, RuleTemplateParser)
        self.assertEqual([item["question_type"] for item in parsed["sections"]], ["short_answer"])
        self.assertEqual([item["header_line"] for item in sections], ["七、语言表达（共1小题）"])
        self.assertEqual(structure_input, lines[:2])
        self.assertTrue(RuleTemplateParser.ANSWER_HEADER_REGEX.fullmatch("答案解析部分"))

    def test_prefixed_answer_booklet_title_is_blocking_in_both_parsers(self):
        lines = ["上海市高一语文参考答案", "总分2分", "一、选择题（共1小题，每题2分）",
                 "1. 答案解析占位内容？"]
        for title in (lines[0], "2025学年度上海市高一语文答案解析", "语文参考答案"):
            with self.subTest(title=title):
                self.assertTrue(RuleTemplateParser.is_answer_boundary(title, 0))
        self.assertFalse(RuleTemplateParser.parse(lines, "answer.docx")["sections"])
        self.assertEqual(_question_paragraphs(lines), [])
        with patch("services.template_search.structure.DocxTextExtractor.extract_paragraphs", return_value=lines):
            result = parse_structure([{"filename": "answer.docx", "media_type": "application/docx", "bytes": b"synthetic"}])
        self.assertFalse(result["complete"])
        self.assertIn("NO_SECTIONS_FOUND", {item["code"] for item in result["review_items"]})

        snapshot = {"template_id": "answer-only", "template_version": 1, "structure_version": 1,
            "source_kind": "upload", "target_region": {"province_code": "310000",
            "city_code": "310100", "data_version": DATA_VERSION}, "source_region": None,
            "complete": result["complete"], "completeness_evidence": result["completeness_evidence"],
            "review_items": result["review_items"], "structure": result["structure"],
            "curriculum": {}, "purpose": "review", "corrections_version": 1}

        class Repository:
            def get_template(self, *_args): return deepcopy(snapshot)
            def create_confirmation(self, _value): raise AssertionError("answer-only sources cannot be confirmed")

        payload = {"template_version": 1, "structure_version": 1, "target_region": snapshot["target_region"],
            "source_completeness_acknowledged": True}
        with self.assertRaises(TemplateUnconfirmable):
            TemplateConfirmations(Repository()).confirm("answer-only", payload)

    def test_subject_only_answer_title_after_short_front_matter_is_still_detected(self):
        lines = ["上海市", "高一", "语文参考答案", "一、选择题（共1小题，每题2分）",
                 "1. 参考答案占位内容？"]
        self.assertTrue(RuleTemplateParser.is_answer_boundary(lines[2], 2))
        self.assertEqual(_question_paragraphs(lines), lines[:2])
        with patch("services.template_search.structure.DocxTextExtractor.extract_paragraphs", return_value=lines):
            result = parse_structure([{"filename": "answer-only.docx", "media_type": "application/docx", "bytes": b"synthetic"}])
        self.assertFalse(result["complete"])

    def test_answer_mentions_and_exam_titles_with_attached_answers_are_not_boundaries(self):
        for text in (
            "上海市高一语文期末测试卷（含参考答案）",
            "上海市高一语文试卷附参考答案",
            "上海市高一语文试题及参考答案",
            "上海市高一语文请结合材料参考答案",
        ):
            with self.subTest(text=text):
                self.assertFalse(RuleTemplateParser.is_answer_boundary(text, 0))
        self.assertTrue(RuleTemplateParser.is_answer_boundary("答案解析部分", 12))
        self.assertFalse(RuleTemplateParser.is_answer_boundary("上海市高一语文参考答案", 8))

    def test_full_exam_title_attached_answer_note_keeps_question_content(self):
        lines = ["上海市高一语文期末测试卷（含参考答案）", "满分2分 考试时间30分钟",
                 "一、选择题（共1小题，每题2分）", "1. 这是一道题，哪项说法正确？根据材料说明理由。"]
        self.assertEqual(len(_question_paragraphs(lines)), len(lines))
        with patch("services.template_search.structure.DocxTextExtractor.extract_paragraphs", return_value=lines):
            result = parse_structure([{"filename": "exam.docx", "media_type": "application/docx", "bytes": b"synthetic"}])
        self.assertTrue(result["complete"])
        self.assertEqual(result["completeness_evidence"]["question_body_coverage"][0]["observed_numbered_bodies"], 1)


if __name__ == "__main__":
    unittest.main()
