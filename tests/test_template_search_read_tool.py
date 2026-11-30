import io
import ssl
import unittest
from unittest.mock import MagicMock, patch

from pypdf import PdfWriter

from services.template_search.read_failures import failure_reason
from services.template_search import read_tool
from services.template_search.read_tool import _validated_file


def pdf_bytes(*, encrypted=False):
    writer = PdfWriter()
    writer.add_blank_page(width=300, height=300)
    if encrypted:
        writer.encrypt("fixture-password")
    target = io.BytesIO()
    writer.write(target)
    return target.getvalue()


class DownloadFileValidationTests(unittest.TestCase):
    def test_octet_stream_is_accepted_only_as_a_parseable_pdf(self):
        media, filename = _validated_file("application/octet-stream", "https://public.example/123.pdf", pdf_bytes())
        self.assertEqual((media, filename), ("application/pdf", "123.pdf"))

    def test_octet_stream_html_and_non_pdf_binary_are_rejected(self):
        for payload in (b"<html><body>login</body></html>", b"PK\x03\x04invalid archive"):
            with self.subTest(payload=payload[:4]), self.assertRaises(ValueError):
                _validated_file("application/octet-stream", "https://public.example/file.pdf", payload)

    def test_pdf_magic_without_parseable_structure_is_rejected(self):
        with self.assertRaises(ValueError):
            _validated_file("application/octet-stream", "https://public.example/file.pdf", b"%PDF-1.7\ntruncated")

    def test_encrypted_pdf_is_rejected_for_all_pdf_mime_types(self):
        encrypted = pdf_bytes(encrypted=True)
        for mime in ("application/pdf", "application/octet-stream"):
            with self.subTest(mime=mime), self.assertRaises(ValueError):
                _validated_file(mime, "https://public.example/file.pdf", encrypted)

    def test_octet_stream_does_not_expand_docx_or_image_support(self):
        for payload in (b"\x89PNG\r\n\x1a\nrest", b"PK\x03\x04archive"):
            with self.subTest(payload=payload[:4]), self.assertRaises(ValueError):
                _validated_file("application/octet-stream", "https://public.example/file.pdf", payload)

    def test_safe_failure_categories_do_not_keep_network_exception_details(self):
        tls = ValueError("source fetch failed")
        tls.__cause__ = ssl.SSLCertVerificationError("certificate detail with internal hostname")
        self.assertEqual(failure_reason(tls), "TLS_CERTIFICATE_REJECTED")
        self.assertEqual(failure_reason(BrokenPipeError("internal connection details")), "INCOMPLETE_RESPONSE")
        self.assertEqual(failure_reason(ValueError("原卷文件类型不在允许范围")), "MIME_NOT_ALLOWED")
        self.assertEqual(failure_reason(ValueError("PDF signature missing"), pdf=True), "PDF_SIGNATURE_MISMATCH")

    def test_fetch_failure_records_only_safe_url_and_category(self):
        jobs = MagicMock()
        url = "https://public.example/paper.pdf?edition=2025"
        with patch.object(read_tool, "fetch_url", side_effect=ValueError("internal host detail")):
            with self.assertRaises(ValueError):
                read_tool._fetch(jobs, {"job_id": "job", "deadline_utc": "2030-01-01T00:00:00+00:00"},
                                 "call", url)
        safe_result = jobs.finish_call.call_args.kwargs["safe_result"]
        self.assertEqual(safe_result["source_url"], url)
        self.assertEqual(safe_result["reason"], "SOURCE_FETCH_REJECTED")
        self.assertNotIn("internal host detail", repr(safe_result))


if __name__ == "__main__":
    unittest.main()
