"""PDF scanner fallback is bounded and leaves every unread page blocking."""
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from services.template_search.pdf_text import extract_pdf_pages
from services.template_search.records import TemplateRecords
from services.template_search.read_tool import _read_file
from services.template_search.structure import parse_structure


class Page:
    def __init__(self, text): self.text = text
    def extract_text(self): return self.text


class Reader:
    def __init__(self, texts, encrypted=False):
        self.pages = [Page(value) for value in texts]
        self.is_encrypted = encrypted


def with_pages(texts, fn, encrypted=False):
    with patch("services.template_search.pdf_text.pypdf.PdfReader",
               return_value=Reader(texts, encrypted)):
        return fn()


class PdfScanOcrTests(unittest.TestCase):
    def test_text_layer_pages_never_enter_ocr(self):
        with patch("services.template_search.pdf_text.prepare_ocr") as build, \
             patch("services.template_search.pdf_text.render_pdf_page") as render:
            result = with_pages(["1. digital page", "2. digital page"],
                                lambda: extract_pdf_pages(b"%PDF-test"))
        self.assertEqual(result["page_texts"], ["1. digital page", "2. digital page"])
        self.assertTrue(result["source_complete"])
        self.assertEqual(result["ocr_pages"], [])
        build.assert_not_called()
        render.assert_not_called()

    def test_only_textless_pages_are_rendered_and_ocrd(self):
        png = b"\x89PNG\r\n\x1a\nfixture"
        with patch("services.template_search.pdf_text.OCR_BIN") as binary, \
             patch("services.template_search.pdf_text.prepare_ocr") as build, \
             patch("services.template_search.pdf_text.render_pdf_page", return_value=png) as render, \
             patch("services.template_search.pdf_text.extract_paragraphs_from_image",
                   return_value=["一、选择题（共1小题，每小题2分）", "1. 扫描页题干完整？"]) as ocr:
            binary.is_file.return_value = True
            result = with_pages(["电子文本", "  ", "另一页电子文本"],
                                lambda: extract_pdf_pages(b"%PDF-test"))
        self.assertEqual(result["page_texts"][1], "一、选择题（共1小题，每小题2分）\n1. 扫描页题干完整？")
        self.assertEqual(result["ocr_pages"], [2])
        self.assertTrue(result["source_complete"])
        render.assert_called_once_with(b"%PDF-test", 2, timeout_seconds=15)
        self.assertEqual(ocr.call_args.args[:1], ("page-2.png",))
        self.assertLessEqual(ocr.call_args.kwargs["timeout_seconds"], 45)
        build.assert_called_once()

    def test_child_process_timeouts_use_the_remaining_search_deadline(self):
        expiry = (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat()
        with patch("services.template_search.pdf_text.OCR_BIN") as binary, \
             patch("services.template_search.pdf_text.prepare_ocr"), \
             patch("services.template_search.pdf_text.render_pdf_page", return_value=b"png") as render, \
             patch("services.template_search.pdf_text.extract_paragraphs_from_image", return_value=["scan text"]) as ocr:
            binary.is_file.return_value = True
            result = with_pages([""], lambda: extract_pdf_pages(b"%PDF-test", deadline_utc=expiry))
        self.assertTrue(result["source_complete"])
        self.assertLess(render.call_args.kwargs["timeout_seconds"], 10)
        self.assertLess(ocr.call_args.kwargs["timeout_seconds"], 10)

    def test_five_scanned_pages_fail_before_rendering_any_page(self):
        with patch("services.template_search.pdf_text.prepare_ocr") as build, \
             patch("services.template_search.pdf_text.render_pdf_page") as render:
            result = with_pages([""] * 5, lambda: extract_pdf_pages(b"%PDF-test"))
        self.assertFalse(result["source_complete"])
        self.assertEqual(result["missing_pages"], [1, 2, 3, 4, 5])
        self.assertEqual(result["errors"][0]["code"], "PDF_OCR_PAGE_LIMIT_EXCEEDED")
        build.assert_not_called()
        render.assert_not_called()

    def test_pdf_bytes_and_page_limits_apply_before_text_or_ocr_work(self):
        with patch("services.template_search.pdf_text.MAX_FILE_BYTES", 16), \
             patch("services.template_search.pdf_text.pypdf.PdfReader") as reader:
            oversized = extract_pdf_pages(b"%PDF-" + b"x" * 12)
        self.assertEqual(oversized["errors"][0]["code"], "PDF_INVALID_OR_TOO_LARGE")
        reader.assert_not_called()

        class UnreadablePage:
            def extract_text(self):
                raise AssertionError("page extraction must stop before page 101")
        document = type("Document", (), {"pages": [UnreadablePage() for _ in range(101)], "is_encrypted": False})()
        with patch("services.template_search.pdf_text.pypdf.PdfReader", return_value=document), \
             patch("services.template_search.pdf_text.prepare_ocr") as build:
            too_many = extract_pdf_pages(b"%PDF-test")
        self.assertEqual(too_many["errors"][0]["code"], "PDF_PAGE_LIMIT_EXCEEDED")
        build.assert_not_called()

    def test_unavailable_ocr_platform_is_explicit_and_keeps_pages_missing(self):
        for cause in ("本地图片OCR需要macOS Vision；当前环境不支持",
                      "本地图片OCR需要已安装的Apple命令行开发工具"):
            with self.subTest(cause=cause), \
                 patch("services.template_search.pdf_text.OCR_BIN") as binary, \
                 patch("services.template_search.pdf_text.prepare_ocr", side_effect=RuntimeError(cause)), \
                 patch("services.template_search.pdf_text.render_pdf_page") as render:
                binary.is_file.return_value = True
                result = with_pages([""], lambda: extract_pdf_pages(b"%PDF-test"))
            self.assertFalse(result["source_complete"])
            self.assertEqual(result["errors"][0]["code"], "OCR_PLATFORM_UNAVAILABLE")
            self.assertTrue(any(token in result["errors"][0]["message"] for token in ("macOS Vision", "Apple命令行")))
            self.assertEqual(result["missing_pages"], [1])
            render.assert_not_called()

    def test_render_and_blank_ocr_fail_closed(self):
        with patch("services.template_search.pdf_text.OCR_BIN") as binary, \
             patch("services.template_search.pdf_text.prepare_ocr"), \
             patch("services.template_search.pdf_text.render_pdf_page",
                   side_effect=RuntimeError("PDF页预览需要已安装的Poppler渲染器")):
            binary.is_file.return_value = True
            rendered = with_pages([""], lambda: extract_pdf_pages(b"%PDF-test"))
        self.assertEqual(rendered["errors"][0]["code"], "PDF_RENDERER_UNAVAILABLE")
        self.assertEqual(rendered["missing_pages"], [1])
        with patch("services.template_search.pdf_text.OCR_BIN") as binary, \
             patch("services.template_search.pdf_text.prepare_ocr"), \
             patch("services.template_search.pdf_text.render_pdf_page", return_value=b"png"), \
             patch("services.template_search.pdf_text.extract_paragraphs_from_image", return_value=[]):
            binary.is_file.return_value = True
            blank = with_pages([""], lambda: extract_pdf_pages(b"%PDF-test"))
        self.assertEqual(blank["errors"][0]["code"], "PDF_OCR_NO_TEXT")
        self.assertFalse(blank["source_complete"])

    def test_expired_search_deadline_stops_before_pdf_or_ocr_work(self):
        past = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        with patch("services.template_search.pdf_text.pypdf.PdfReader") as reader:
            result = extract_pdf_pages(b"%PDF-test", deadline_utc=past)
        reader.assert_not_called()
        self.assertEqual(result["errors"][0]["code"], "PDF_OCR_DEADLINE_EXCEEDED")
        self.assertFalse(result["source_complete"])

    def test_structure_does_not_mark_ocr_platform_failure_complete(self):
        parsed = {"page_texts": [], "page_count": 1, "ocr_pages": [1], "missing_pages": [1],
            "errors": [{"code": "OCR_PLATFORM_UNAVAILABLE", "message": "macOS Vision unavailable", "pages": [1]}],
            "source_complete": False}
        with patch("services.template_search.structure.extract_pdf_pages", return_value=parsed):
            result = parse_structure([{"filename": "scan.pdf", "media_type": "application/pdf", "bytes": b"%PDF-test"}])
        self.assertFalse(result["complete"])
        self.assertIn("OCR_PLATFORM_UNAVAILABLE", {item["code"] for item in result["review_items"]})
        self.assertFalse(result["completeness_evidence"]["source_complete"])

    def test_read_tool_passes_the_search_deadline_into_candidate_parsing(self):
        deadline = (datetime.now(timezone.utc) + timedelta(seconds=90)).isoformat()
        snapshot = {"template_id": "t", "template_version": 1, "structure_version": 1,
            "source_region": None, "source_region_evidence": None, "match": {}, "complete": False,
            "candidate_eligible": False, "completeness_evidence": {}}
        record_writer = Mock(create_search_candidate=Mock(return_value=snapshot))
        jobs = Mock()
        job = {"job_id": "job", "deadline_utc": deadline, "search_context": {"target_region": {},
            "curriculum": {}, "purpose": "practice", "prompt": ""}}
        with patch("services.template_search.read_tool._validated_file", return_value=("application/pdf", "paper.pdf")):
            _read_file(jobs, record_writer, job, "call", "https://papers.example/paper.pdf",
                SimpleNamespace(content_type="application/pdf", body=b"%PDF-test"))
        self.assertEqual(record_writer.create_search_candidate.call_args.kwargs["deadline_utc"], deadline)

    @patch('services.template_search.policy.SEARCH_ENABLED', True)
    def test_expired_deadline_cannot_persist_a_search_candidate(self):
        deadline = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        writer = Mock()
        with patch("services.template_search.records.validate_files", return_value=[{"filename": "paper.pdf",
                "bytes": b"%PDF-test", "media_type": "application/pdf"}]), \
             patch("services.template_search.records.parse_structure", return_value={}) as parse:
            with self.assertRaises(TimeoutError):
                TemplateRecords(writer, writer).create_search_candidate([("paper.pdf", b"%PDF-test")],
                    target_region={}, curriculum={}, purpose="practice", search_job_id="job",
                    source_url="https://papers.example/paper.pdf", source_title="paper", deadline_utc=deadline)
        self.assertEqual(parse.call_args.kwargs["deadline_utc"], deadline)
        writer.save_version.assert_not_called()


if __name__ == "__main__":
    unittest.main()
