"""Word settings carry `<w:drawingGrid...>`; picture detection must look at content parts only."""
import io
import unittest
import zipfile

from docx import Document
from docx.shared import Inches
from PIL import Image

from services.requirements.extract import docx_has_pictures, docx_text


def build(settings_marker: bytes = b"", document_marker: bytes = b"", picture: bool = False) -> bytes:
    doc = Document()
    doc.add_paragraph("出卷管理要求：考查范围1-8课。")
    if picture:
        image = io.BytesIO()
        Image.new("RGB", (120, 60), "white").save(image, format="PNG")
        image.seek(0)
        doc.add_picture(image, width=Inches(1.2))
    buffer = io.BytesIO()
    doc.save(buffer)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(buffer.getvalue())) as reader, zipfile.ZipFile(out, "w") as writer:
        for item in reader.infolist():
            data = reader.read(item.filename)
            if item.filename == "word/settings.xml" and settings_marker:
                data = data.replace(b"</w:settings>", settings_marker + b"</w:settings>")
            if item.filename == "word/document.xml" and document_marker:
                data = data.replace(b"</w:body>", document_marker + b"</w:body>")
            writer.writestr(item, data)
    return out.getvalue()


class DocxExtractTests(unittest.TestCase):
    def test_drawing_grid_settings_are_not_content_pictures(self):
        marker = b'<w:drawingGridVerticalSpacing w:val="312"/>'
        payload = build(settings_marker=marker)
        self.assertIn("出卷管理要求", docx_text(payload))
        self.assertFalse(docx_has_pictures(payload))

    def test_text_is_still_readable_when_the_document_has_pictures(self):
        payload = build(picture=True)
        self.assertTrue(docx_has_pictures(payload))
        self.assertIn("出卷管理要求", docx_text(payload))

    def test_text_box_or_object_marker_counts_as_picture(self):
        self.assertTrue(docx_has_pictures(build(document_marker=b"<w:drawing/>")))
        self.assertTrue(docx_has_pictures(build(document_marker=b'<w:pict><v:shape id="s1"/></w:pict>')))


if __name__ == "__main__":
    unittest.main()
