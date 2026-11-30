"""Synthetic direct behavior checks for layout evidence and uncertainty."""
import io
import unittest

from docx import Document
from docx.shared import Inches
from pypdf import PdfWriter

from services.reference_layout import extract_reference_layout
from services.reference_layout.ocr_rows import merge_ocr_rows
from services.reference_layout.pdf_bbox import _BBox
from services.reference_layout.question_labels import label_candidate


class ReferenceLayoutExtractTests(unittest.TestCase):
    def test_docx_reads_page_setup_and_preserves_flow_blocks(self):
        document = Document()
        document.sections[0].page_width = Inches(8.27)
        document.sections[0].page_height = Inches(11.69)
        document.sections[0].left_margin = Inches(1)
        document.add_paragraph("题目区域")
        raw = io.BytesIO()
        document.save(raw)

        result = extract_reference_layout("paper.docx", "", raw.getvalue())
        self.assertAlmostEqual(result["sections"][0]["page_size_pt"]["width"], 595.45)
        self.assertEqual(result["sections"][0]["margins_pt"]["left"], 72)
        self.assertEqual(result["blocks"][0]["text"], "题目区域")
        self.assertIsNone(result["blocks"][0]["box"])
        self.assertEqual(result["reliability"]["status"], "review_required")

    def test_pdf_does_not_invent_text_boxes_or_columns(self):
        writer = PdfWriter()
        writer.add_blank_page(width=612, height=792)
        raw = io.BytesIO()
        writer.write(raw)

        result = extract_reference_layout("paper.pdf", "application/pdf", raw.getvalue())
        self.assertEqual(result["pages"][0]["page_size_pt"], {"width": 612, "height": 792})
        self.assertIsNone(result["pages"][0]["columns"])
        self.assertIn("PDF_PAGE_NO_TEXT", [item["code"] for item in result["reliability"]["issues"]])

    def test_poppler_bbox_layout_keeps_physical_page_and_line_box(self):
        parser = _BBox()
        parser.feed('<page width="612" height="792"><flow><block><line xMin="20" yMin="30" '
                    'xMax="100" yMax="44"><word xMin="20" yMin="30" xMax="100" '
                    'yMax="44">1. 题目</word></line></block></flow></page>')
        self.assertEqual(parser.pages[0]["width"], 612)
        self.assertEqual(parser.pages[0]["lines"][0]["bbox"], [20, 30, 100, 44])
        self.assertEqual(parser.pages[0]["lines"][0]["text"], "1. 题目")

def test_number_labels_keep_parent_subquestion_and_skip_section_numerals(self):
    parent = label_candidate("12. 根据材料作答")
    child = label_candidate("（1）说明理由", parent["next_parent"])
    section = label_candidate("一、语言积累")
    self.assertEqual(parent["question_ref"], "q12")
    self.assertEqual(child["question_ref"], "q12.1")
    self.assertIsNone(section["question_ref"])


def _row(text, left, bottom, width, height, confidence=1.0):
    return {"text": text, "confidence": confidence, "bbox": [left, bottom, width, height]}


class OcrRowMergeTests(unittest.TestCase):
    def test_filtered_backbone_survives_and_raw_gap_fills_column_position(self):
        filtered = [_row("13.回顾名著作品", 0.03, 0.60, 0.40, 0.03),
                    _row("14. 下列表述", 0.03, 0.50, 0.40, 0.03)]
        raw = [_row("12. 进入初中", 0.02, 0.90, 0.42, 0.03),
               _row("13.回顾名著作品", 0.03, 0.60, 0.40, 0.03)]
        merged = merge_ocr_rows(filtered, raw, 2000, 3000)
        self.assertEqual([row["text"] for row in merged][:2], ["12. 进入初中", "13.回顾名著作品"])
        self.assertEqual(merged[0]["row_source"], "raw_full_image")
        self.assertEqual(merged[1]["row_source"], "color_filtered")
        self.assertEqual(len(merged), 3)

    def test_low_confidence_wide_box_cannot_suppress_high_confidence_print(self):
        filtered = [_row("标题行", 0.05, 0.30, 0.90, 0.03)]
        raw = [_row("涂鸦线条遮挡", 0.04, 0.90, 0.92, 0.10, confidence=0.3),
               _row("12. 进入初中", 0.02, 0.92, 0.42, 0.03, confidence=1.0)]
        merged = merge_ocr_rows(filtered, raw, 2000, 3000)
        self.assertTrue(any("12. 进入初中" in row["text"] for row in merged))

    def test_equal_confidence_duplicates_and_out_of_bounds_rows_are_dropped(self):
        filtered = [_row("甲行", 0.05, 0.30, 0.40, 0.03)]
        raw = [_row("甲行重复", 0.05, 0.30, 0.40, 0.03),
               _row("顶边越界", 0.10, 1.05, 0.30, 0.08)]
        merged = merge_ocr_rows(filtered, raw, 2000, 3000)
        self.assertEqual([row["text"] for row in merged], ["甲行"])
        clamped = merge_ocr_rows([], [_row("底部贴边", 0.10, 0.995, 0.30, 0.03)], 2000, 3000)
        self.assertEqual(len(clamped), 1)
        self.assertAlmostEqual(clamped[0]["bbox"][1] + clamped[0]["bbox"][3], 1.0)


if __name__ == "__main__":
    unittest.main()
