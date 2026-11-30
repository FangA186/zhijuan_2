"""Focused behavior tests for the shared reference-layout renderer."""
from io import BytesIO
import unittest
from zipfile import ZipFile

from pypdf import PdfReader

from services.workbench.blank_template import render_blank_artifacts
from services.workbench.layout_workflow import binding_hash
from services.workbench.reference_layout_renderer import LayoutRenderError, render_reference_template


def _docx_text(data):
    with ZipFile(BytesIO(data)) as archive:
        return archive.read("word/document.xml").decode()


def _seal(lock):
    lock.update(locked_version=lock["version"], locked_layout_hash=lock["layout_hash"],
        locked_source_sha256=lock["source_sha256"],
        locked_bindings_hash=binding_hash(lock.get("question_bindings", []), lock.get("header_bindings", []),
                                          lock.get("material_group_bindings", [])))
    return lock


def _lock(height=120):
    return _seal({"status": "LOCKED", "version": 2, "layout_hash": "layout-v2",
        "source_sha256": "source-sha", "layout": {"pages": [{"page": 1,
            "page_size_pt": {"width": 612, "height": 792}, "elements": [
                {"id": "title", "role": "fixed", "type": "text", "content_ref": "title",
                 "confidence": 1, "bbox": {"x": 180, "y": 30, "width": 252, "height": 28},
                 "style": {"font_size_pt": 16, "bold": True}, "text": "OLD_ANSWER_SENTINEL"},
                {"id": "q1", "role": "question", "type": "region", "question_ref": "src-q1",
                 "confidence": 1, "bbox": {"x": 60, "y": 90, "width": 492, "height": height},
                 "style": {"font_size_pt": 12}},
                {"id": "answer1", "role": "answer_space", "type": "line", "question_ref": "src-q1",
                 "confidence": 1, "bbox": {"x": 60, "y": 220, "width": 492, "height": 18}},
                {"id": "grid", "role": "fixed", "type": "table", "confidence": 1,
                 "bbox": {"x": 60, "y": 300, "width": 492, "height": 48}, "rows": [["甲", "乙"]]}]}]}})


class ReferenceLayoutRendererTests(unittest.TestCase):
    def test_source_text_is_only_in_explicit_teacher_preview(self):
        candidate = {"status": "REVIEW_REQUIRED", "version": 1, "layout_hash": "candidate",
            "source_sha256": "source", "layout": {"pages": [{"page": 1,
                "page_size_pt": {"width": 612, "height": 792}, "elements": [
                    {"id": "printed", "role": "unknown", "type": "text", "text": "REFERENCE_PRINTED",
                     "handwriting_status": "printed", "confidence": 0.8,
                     "bbox": {"x": 30, "y": 30, "width": 120, "height": 20}},
                    {"id": "handwriting", "role": "unknown", "type": "text", "text": "PRIVATE_HANDWRITING",
                     "handwriting_status": "unknown", "confidence": 0.8,
                     "bbox": {"x": 30, "y": 60, "width": 120, "height": 20}}]}]}}
        docx, _, report = render_reference_template(candidate,
            {"questions": [], "fields": {}, "require_complete_questions": False,
             "require_complete_fields": False}, preview=True, preview_mode="source_restore")
        text = _docx_text(docx)
        self.assertEqual(report["status"], "PREVIEW")
        self.assertFalse(report["accepted"])
        self.assertIn("REFERENCE_PRINTED", text)
        self.assertIn("PRIVATE_HANDWRITING", text)
        self.assertIn("可能包含原答案或批注", "".join(issue["message"] for issue in report["issues"]))

    def test_photo_preview_preserves_ratio_and_never_renders_unclassified_ocr(self):
        candidate = {"status": "REVIEW_REQUIRED", "version": 1, "layout_hash": "candidate",
            "source_sha256": "source", "preview_scale": "source_pixels_unscaled",
            "layout": {"pages": [{"page": 1, "page_size_pt": None,
                "source_pixel_size": [2000, 3000], "elements": [{"id": "ocr-1", "role": "unknown",
                    "type": "text", "text": "OLD_ANSWER_SENTINEL", "question_ref": "candidate-q1",
                    "confidence": 0.6, "bbox": None,
                    "bbox_px": {"x": 100, "y": 200, "width": 300, "height": 100}}]}]}}
        docx, pdf, report = render_reference_template(candidate,
            {"questions": [], "fields": {}, "require_complete_questions": False,
             "require_complete_fields": False}, preview=True)
        self.assertEqual(report["status"], "PREVIEW")
        self.assertFalse(report["accepted"])
        self.assertAlmostEqual(report["preview_scale_factor"], 0.5)
        self.assertIn("PREVIEW_ELEMENT_UNCLASSIFIED", {issue["code"] for issue in report["issues"]})
        self.assertNotIn("OLD_ANSWER_SENTINEL", _docx_text(docx))
        page = PdfReader(BytesIO(pdf)).pages[0]
        self.assertAlmostEqual(float(page.mediabox.width) / float(page.mediabox.height), 2 / 3, places=2)

    def test_blank_template_uses_locked_source_question_label(self):
        structure = {"schema_version": 1, "template_id": "template", "version": 1,
            "header": {"title": "新试卷", "total_score_x100": 100, "duration_minutes": 40,
                "student_fields": [], "source_region": None},
            "layout": {"paper_size": "A4", "columns": 1, "font_size_pt": 12},
            "sections": [{"id": "s1", "title": "题目", "score_x100": 100, "questions": [
                {"id": "q12-1", "number_label": "(1)", "kind": "short_answer", "score_x100": 100,
                 "source_pages": [1], "answer_space": {"lines": 1, "height_mm": None}, "children": []}]}],
            "material_groups": [], "unresolved": []}
        lock = _lock()
        lock["structure_version"] = 1
        lock["question_bindings"] = [{"question_ref": "src-q1", "structure_question_id": "q12-1"}]
        lock["header_bindings"] = [{"content_ref": "title", "structure_field": "title"}]
        _seal(lock)
        docx, pdf, report = render_blank_artifacts(structure, lock)
        with ZipFile(BytesIO(docx)) as archive:
            xml = archive.read("word/document.xml").decode()
        self.assertIn("(1)（1分）", xml)
        self.assertEqual(len(PdfReader(BytesIO(pdf)).pages), 1)
        self.assertEqual(report["status"], "FIT")

    def test_locked_layout_renders_editable_files_and_replaces_old_header(self):
        docx, pdf, report = render_reference_template(_lock(), {"fields": {"title": "新试卷"},
            "questions": [{"id": "src-q1", "text": "新题目内容", "answer_space_height_pt": 18}]})
        with ZipFile(BytesIO(docx)) as archive:
            xml = archive.read("word/document.xml").decode()
        self.assertIn("新试卷", xml)
        self.assertIn("新题目内容", xml)
        self.assertNotIn("OLD_ANSWER_SENTINEL", xml)
        self.assertEqual(len(PdfReader(BytesIO(pdf), strict=True).pages), 1)
        self.assertEqual((report["status"], report["accepted"], report["page_count"]), ("FIT", True, 1))

    def test_oversize_question_returns_region_delta_without_shrinking(self):
        with self.assertRaises(LayoutRenderError) as raised:
            render_reference_template(_lock(height=12), {"fields": {"title": "新试卷"},
                "questions": [{"id": "src-q1", "text": "很长" * 100, "answer_space_height_pt": 0}]})
        report = raised.exception.fit_report
        self.assertEqual(report["status"], "OVERFLOW")
        self.assertEqual(report["overflow"][0]["question_id"], "src-q1")
        self.assertGreater(report["overflow"][0]["delta_pt"], 0)

    def test_locked_preview_never_becomes_accepted(self):
        _, _, report = render_reference_template(_lock(), {"fields": {}, "questions": [],
            "require_complete_questions": False, "require_complete_fields": False}, preview=True)
        self.assertEqual(report["status"], "PREVIEW")
        self.assertFalse(report["accepted"])


if __name__ == "__main__": unittest.main()
