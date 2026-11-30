"""Legacy Word uploads are sniffed by content and converted before any parse attempt."""
import io
import unittest
import zipfile
from unittest.mock import patch

from services.template_search import storage


def _docx_bytes(body="<w:document xmlns:w='http://schemas.openxmlformats.org/wordprocessingml/2006/main'/>"):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("word/document.xml", body)
    return buffer.getvalue()


class LegacyAdmissionTests(unittest.TestCase):
    def test_doc_extension_with_zip_content_is_accepted_as_docx(self):
        data = _docx_bytes()
        prepared = storage.validate_files([("paper.doc", data)])
        self.assertEqual(prepared[0]["media_type"], storage.MEDIA_DOCX)

    def test_ole2_word_file_is_converted_and_renamed(self):
        data = storage._OLE2_MAGIC + b"payload" + storage._WORD_STREAM
        with patch("services.template_documents.source_conversion.legacy_to_docx",
                   return_value=_docx_bytes()) as converter:
            prepared = storage.validate_files([("legacy.doc", data)])[0]
        converter.assert_called_once()
        self.assertEqual(prepared["media_type"], storage.MEDIA_DOCX)
        self.assertEqual(prepared["filename"], "legacy.docx")
        self.assertEqual(prepared["converted_from"], storage.MEDIA_DOC)

    def test_conversion_failure_rejects_with_actionable_reason(self):
        data = storage._OLE2_MAGIC + b"payload" + storage._WORD_STREAM
        with patch("services.template_documents.source_conversion.legacy_to_docx",
                   side_effect=ValueError("旧版格式转换失败；请在 Word/WPS 中另存为 .docx 后重新上传")):
            with self.assertRaisesRegex(ValueError, "另存为 .docx"):
                storage.validate_files([("legacy.doc", data)])

    def test_ole2_without_word_stream_is_rejected_as_not_word(self):
        data = storage._OLE2_MAGIC + b"xlsxpayload"
        with self.assertRaisesRegex(ValueError, "不是 Word 文档"):
            storage.validate_files([("table.doc", data)])

    def test_rtf_is_converted(self):
        with patch("services.template_documents.source_conversion.legacy_to_docx",
                   return_value=_docx_bytes()) as converter:
            prepared = storage.validate_files([("note.rtf", b"{\\rtf1 hello}")])[0]
        self.assertEqual(prepared["filename"], "note.docx")
        self.assertEqual(prepared["converted_from"], storage.MEDIA_RTF)
        self.assertEqual(converter.call_args.kwargs["extension"], ".rtf")

    def test_unknown_content_is_rejected_with_supported_list(self):
        with self.assertRaisesRegex(ValueError, "无法识别的文件格式"):
            storage.validate_files([("paper.docx", b"plain text")])

    def test_uppercase_extension_is_accepted(self):
        prepared = storage.validate_files([("PAPER.DOCX", _docx_bytes())])
        self.assertEqual(prepared[0]["media_type"], storage.MEDIA_DOCX)

    def test_ole2_mislabeled_as_docx_is_converted_not_misparsed(self):
        data = storage._OLE2_MAGIC + b"payload" + storage._WORD_STREAM
        with patch("services.template_documents.source_conversion.legacy_to_docx",
                   return_value=_docx_bytes()):
            prepared = storage.validate_files([("paper.docx", data)])[0]
        self.assertEqual(prepared["filename"], "paper.docx")
        self.assertEqual(prepared["converted_from"], storage.MEDIA_DOC)

    def test_rtf_content_with_doc_extension_is_converted(self):
        with patch("services.template_documents.source_conversion.legacy_to_docx",
                   return_value=_docx_bytes()) as converter:
            prepared = storage.validate_files([("paper.doc", b"{\\rtf1 hello}")])[0]
        self.assertEqual(prepared["converted_from"], storage.MEDIA_RTF)
        self.assertEqual(converter.call_args.kwargs["extension"], ".rtf")

    def test_file_without_supported_extension_is_rejected_clearly(self):
        with self.assertRaisesRegex(ValueError, "只支持"):
            storage.validate_files([("paper", _docx_bytes())])

    def test_zip_without_document_xml_is_rejected_as_corrupt_docx(self):
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w") as archive:
            archive.writestr("readme.txt", "not a word document")
        with self.assertRaisesRegex(ValueError, "DOCX 文件已损坏"):
            storage.validate_files([("paper.docx", buffer.getvalue())])

    def test_pdf_named_as_docx_is_rejected_not_misparsed(self):
        with self.assertRaisesRegex(ValueError, "不匹配"):
            storage.validate_files([("paper.docx", b"%PDF-1.7 ...")])


if __name__ == "__main__":
    unittest.main()
