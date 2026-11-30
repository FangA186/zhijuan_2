"""DOCX package reuse behavior with a real two-column LibreOffice render."""
from hashlib import sha256
from io import BytesIO
import unittest
from zipfile import ZipFile

from docx import Document
from docx.oxml.ns import qn
from docx.shared import Inches
from pypdf import PdfReader

from services.reference_layout.extract import extract_reference_layout
from services.workbench.layout_workflow import binding_hash
from services.workbench.reference_layout_docx_source import reuse_source_package
from services.workbench.reference_layout_renderer import render_reference_template


MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def _source_docx(alternate_headers=False):
    document = Document()
    section = document.sections[0]
    section.page_width, section.page_height = Inches(8.5), Inches(11)
    section.header.paragraphs[0].text = "OLD_HEADER_ANSWER"
    section.footer.paragraphs[0].text = "FIXED_FOOTER"
    if alternate_headers:
        section.different_first_page_header_footer = True
        section.first_page_header.paragraphs[0].text = "FIRST_HEADER_SENTINEL"
        section.even_page_header.paragraphs[0].text = "EVEN_HEADER_SENTINEL"
        document.settings.odd_and_even_pages_header_footer = True
    document.add_paragraph("FIXED_INSTRUCTION")
    document.add_paragraph("OLD_QUESTION_ANSWER_SENTINEL")
    table = document.add_table(rows=1, cols=1)
    table.style = "Table Grid"
    table.cell(0, 0).text = "TABLE_FIXED_TEXT"
    columns = section._sectPr.xpath("./w:cols")[0]
    columns.set(qn("w:num"), "2")
    columns.set(qn("w:space"), "720")
    data = BytesIO()
    document.save(data)
    return data.getvalue()


def _lock(source):
    extracted = extract_reference_layout("fixture.docx", MIME, source)
    blocks = {item["source_id"]: item for item in extracted["blocks"]}
    digest = sha256(source).hexdigest()
    def reviewed(): return {"source_sha256": digest, "layout_version": 1, "disposition": "include"}
    elements = []
    for source_id, block in blocks.items():
        if block.get("role") == "header":
            role, ref, fixed = "fixed", "title", None
        elif block.get("role") == "footer":
            role, ref, fixed = "fixed", None, block["text"]
        elif block.get("text") == "OLD_QUESTION_ANSWER_SENTINEL":
            role, ref, fixed = "question", "q1", None
        else:
            role, ref = "fixed", None
            fixed = block.get("text") or "".join(text for row in block.get("rows", []) for text in row)
        box = {"x": 72, "y": 72, "width": 210, "height": 100} if role == "question" else {
            "x": 30, "y": 30, "width": 552, "height": 720}
        elements.append({"id": source_id, "source_ids": [source_id], "role": role,
            "type": "table" if block["type"] == "table" else "text",
            "text": block.get("text"), "rows": block.get("rows"), "fixed_text": fixed,
            "content_ref": ref, "question_ref": ref if role == "question" else None,
            "confidence": 1, "reviewed": reviewed(), "handwriting_status": "print",
            "bbox": box, "style": {}})
    elements.extend([{"id": f"column-{index}", "role": "column", "type": "region",
        "bbox": {"x": 36 + index * 270, "y": 72, "width": 252, "height": 648},
        "confidence": 1} for index in range(2)])
    lock = {"status": "LOCKED", "version": 1, "source_sha256": digest,
        "layout_hash": "docx-layout", "source_files": [{"asset_id": "source1",
            "filename": "fixture.docx", "sha256": digest}], "layout": {"pages": [{"page": 1,
            "page_size_pt": {"width": 612, "height": 792}, "columns": 2, "elements": elements}]},
        "question_bindings": [{"question_ref": "q1", "structure_question_id": "q1",
            "template_slot_id": "slot1"}], "header_bindings": [{"content_ref": "title",
            "structure_field": "title"}], "material_group_bindings": []}
    lock.update(locked_version=1, locked_source_sha256=digest, locked_layout_hash="docx-layout",
        locked_bindings_hash=binding_hash(lock["question_bindings"], lock["header_bindings"], []))
    return lock


class SourceDocxReuseTests(unittest.TestCase):
    def test_reuses_two_column_package_table_and_header_footer_without_old_answer(self):
        source = _source_docx()
        docx, pdf, report = render_reference_template(_lock(source), {"fields": {"title": "NEW_TITLE"},
            "questions": [{"id": "q1", "text": "NEW_QUESTION"}]}, source_docx=source)
        with ZipFile(BytesIO(docx)) as package:
            body = package.read("word/document.xml").decode()
            header = package.read("word/header1.xml").decode()
            footer = package.read("word/footer1.xml").decode()
        self.assertIn('w:num="2"', body)
        self.assertIn("TABLE_FIXED_TEXT", body)
        self.assertNotIn("OLD_QUESTION_ANSWER_SENTINEL", body)
        self.assertIn("NEW_QUESTION", body)
        self.assertNotIn("OLD_HEADER_ANSWER", header)
        self.assertIn("NEW_TITLE", header)
        self.assertIn("FIXED_FOOTER", footer)
        self.assertEqual(len(PdfReader(BytesIO(pdf)).pages), 1)
        self.assertEqual((report["status"], report["accepted"]), ("FIT", True))

    def test_excluded_and_first_even_headers_are_never_silently_copied(self):
        source = _source_docx(alternate_headers=True)
        lock = _lock(source)
        header = next(element for page in lock["layout"]["pages"] for element in page["elements"]
                      if element.get("source_ids", [""])[0] == "docx-header1-p1")
        header.update(role="excluded", reviewed={"source_sha256": lock["source_sha256"],
            "layout_version": 1, "disposition": "exclude", "exclude_reason": "原卷答案文字"})
        output = reuse_source_package(source, lock, {"fields": {"title": "NEW_TITLE"},
            "questions": [{"id": "q1", "text": "NEW_QUESTION"}]}, {})
        with ZipFile(BytesIO(output)) as package:
            xml = "".join(package.read(name).decode() for name in package.namelist()
                if name.startswith("word/header") and name.endswith(".xml"))
        self.assertNotIn("OLD_HEADER_ANSWER", xml)
        self.assertNotIn("FIRST_HEADER_SENTINEL", xml)
        self.assertNotIn("EVEN_HEADER_SENTINEL", xml)
        self.assertGreaterEqual(xml.count("NEW_TITLE"), 2)


if __name__ == "__main__": unittest.main()
