import unittest
from io import BytesIO

from docx import Document
from docx.shared import Cm, Pt

from services.workbench.live_document import build_live_document


def question(local_id, prompt, options=(), children=(), kind="single_choice"):
    return {"local_id": local_id, "kind": kind, "prompt": [{"type": "text", "text": text} for text in prompt],
            "options": [{"id": key, "content": [{"type": "text", "text": value}]} for key, value in options],
            "children": list(children)}


def job(slots):
    return {"spec_snapshot": {"title": "测试卷", "sections": [{"id": "sec-1", "title": "一、阅读"}]},
            "plan_snapshot": {"slots": slots}}


def paragraphs(payload):
    return [p.text for p in Document(BytesIO(payload)).paragraphs if p.text.strip()]


class LiveDocumentTests(unittest.TestCase):
    def test_empty_generation_has_placeholder(self):
        texts = paragraphs(build_live_document(job([]), []))
        self.assertIn("测试卷", texts)
        self.assertTrue(any("正在等待第一题完成" in text for text in texts))

    def test_partial_generation_marks_pending_slot(self):
        rows = [{"slot_id": "a", "candidate": {"public": question("q1", ["第一题。"])}}]
        texts = paragraphs(build_live_document(job([{"slot_id": "a", "section_id": "sec-1"},
                                                  {"slot_id": "b", "section_id": "sec-1"}]), rows))
        self.assertIn("一、阅读", texts)
        self.assertTrue(any("本题正在生成" in text for text in texts))

    def test_first_sentence_is_not_repeated(self):
        rows = [{"slot_id": "a", "candidate": {"public": question("q1", ["第一句。", "第二句。"])}}]
        texts = paragraphs(build_live_document(job([{"slot_id": "a", "section_id": "sec-1"}]), rows))
        self.assertEqual(sum("第一句" in text for text in texts), 1)
        self.assertIn("1. 第一句。", texts)
        self.assertIn("第二句。", texts)

    def test_material_group_children_are_numbered_in_order(self):
        group = question("mg", ["材料正文。"], kind="material_group",
                         children=[question("mg.1", ["子题一。"]), question("mg.2", ["子题二。"])])
        rows = [{"slot_id": "a", "candidate": {"public": group}}]
        texts = paragraphs(build_live_document(job([{"slot_id": "a", "section_id": "sec-1"}]), rows))
        self.assertIn("1. 子题一。", texts)
        self.assertIn("2. 子题二。", texts)
        self.assertNotIn("1. 材料正文。", texts)

    def test_source_docx_styles_and_page_setup_are_reused(self):
        source = Document()
        source.sections[0].top_margin = Cm(1.1)
        source.sections[0].left_margin = Cm(1.5)
        source.styles["Normal"].font.size = Pt(15)
        source.sections[0].header.paragraphs[0].text = "原卷页眉"
        source.add_paragraph("原卷正文不应出现在预览里")
        buffer = BytesIO(); source.save(buffer)
        rows = [{"slot_id": "a", "candidate": {"public": question("q1", ["生成题。"])}}]
        rendered = build_live_document(job([{"slot_id": "a", "section_id": "sec-1"}]), rows, buffer.getvalue())
        document = Document(BytesIO(rendered))
        self.assertAlmostEqual(document.sections[0].top_margin, Cm(1.1), delta=1000)
        self.assertAlmostEqual(document.sections[0].left_margin, Cm(1.5), delta=1000)
        self.assertEqual(document.styles["Normal"].font.size, Pt(15))
        self.assertIn("原卷页眉", document.sections[0].header.paragraphs[0].text)
        self.assertNotIn("原卷正文不应出现在预览里", [p.text for p in document.paragraphs])

    def test_options_are_rendered_with_labels(self):
        rows = [{"slot_id": "a", "candidate": {"public": question(
            "q1", ["选择。"], options=[("A", "甲"), ("B", "乙")])}}]
        texts = paragraphs(build_live_document(job([{"slot_id": "a", "section_id": "sec-1"}]), rows))
        self.assertIn("A. 甲", texts)
        self.assertIn("B. 乙", texts)


if __name__ == "__main__":
    unittest.main()
