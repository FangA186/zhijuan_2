"""A lightweight DOCX of the questions generated so far, for live preview only.

Deliberately not the delivered paper: no original layout, no scoring frames and
no answer areas. It exists so the teacher sees each question appear while
generation is still running, rendered as a real Word document in the page.
"""
from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt


def _base_document(source_docx):
    """Reuse the source DOCX styles, page setup and header, but none of its body."""
    if not source_docx:
        return Document()
    try:
        document = Document(BytesIO(source_docx))
        body = document.element.body
        for child in list(body):
            if not child.tag.endswith("}sectPr"):
                body.remove(child)
        for section in document.sections:
            for paragraph in section.footer.paragraphs:
                paragraph.text = ""
        return document
    except Exception:
        return Document()


def _add_title(document, title):
    paragraph = document.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run(title)
    run.bold = True
    run.font.size = Pt(16)
    run.font.name = "黑体"
    fonts = run._element.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn("w:eastAsia"), "黑体")


def _add_body(document, text, indent=True):
    paragraph = document.add_paragraph(text)
    paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    if indent:
        paragraph.paragraph_format.first_line_indent = Cm(0.74)
    return paragraph


def _first_text(public):
    for block in public.get("prompt") or []:
        if block.get("type") == "text" and (block.get("text") or "").strip():
            return block["text"].strip()
    return "（材料与题目如下）"


def _add_blocks(document, blocks, skip_first=False):
    skipped = False
    for block in blocks or []:
        kind = block.get("type")
        if kind == "text":
            text = (block.get("text") or "").strip()
            if not text:
                continue
            if skip_first and not skipped:
                skipped = True
                continue
            _add_body(document, text)
        elif kind == "table":
            rows = [block.get("headers") or []] + list(block.get("rows") or [])
            columns = max((len(row) for row in rows), default=1)
            table = document.add_table(rows=0, cols=columns)
            for row in rows:
                cells = table.add_row().cells
                for index, value in enumerate(row):
                    if index < len(cells):
                        cells[index].text = str(value)
        elif kind == "asset":
            document.add_paragraph("［图片：成卷时按原版式放入］")


def _add_options(document, public):
    for option in public.get("options") or []:
        label = option.get("id") or ""
        text = " ".join(block.get("text") or "" for block in option.get("content") or []
                        if block.get("type") == "text").strip()
        if text:
            _add_body(document, f"{label}. {text}" if label else text, indent=False)


def _render_question(document, public, number):
    """Render one generated question and its children; return the last number used."""
    prompt = public.get("prompt") or []
    if public.get("kind") == "material_group":
        _add_blocks(document, prompt)
        for child in public.get("children") or []:
            number = _render_question(document, child, number + 1)
        return number
    _add_body(document, f"{number}. {_first_text(public)}", indent=False)
    _add_blocks(document, prompt, skip_first=True)
    _add_options(document, public)
    for child in public.get("children") or []:
        number = _render_question(document, child, number + 1)
    return number


def build_live_document(job, rows, source_docx=None):
    spec = (job or {}).get("spec_snapshot") or {}
    plan = (job or {}).get("plan_snapshot") or {}
    by_slot = {row["slot_id"]: row["candidate"]["public"] for row in rows or []}
    titles = {section.get("id"): section.get("title") or "" for section in spec.get("sections") or []}
    document = _base_document(source_docx)
    if not document.sections:
        section = document.add_section()
    if source_docx is None:
        section = document.sections[0]
        section.top_margin = Cm(2.2); section.bottom_margin = Cm(2.2)
        section.left_margin = Cm(2.4); section.right_margin = Cm(2.4)
        style = document.styles["Normal"]; style.font.name = "宋体"; style.font.size = Pt(10.5)
    _add_title(document, spec.get("title") or "学生试卷（生成中）")
    total = len(plan.get("slots") or []) or spec.get("total_questions") or "?"
    _add_body(document, f"单元进度 {len(by_slot)} / {total}；此预览沿用原卷字体与页边距，但不含原卷版式，最终以成卷文件为准。", indent=False)
    if not by_slot:
        _add_body(document, "正在等待第一题完成…", indent=False)
    number = 0; current = object()
    for slot in plan.get("slots") or []:
        if slot.get("section_id") != current:
            current = slot.get("section_id")
            if titles.get(current):
                heading = document.add_paragraph()
                run = heading.add_run(titles[current]); run.bold = True; run.font.size = Pt(12)
                run.font.name = "黑体"; run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), "黑体")
        public = by_slot.get(slot.get("slot_id"))
        if not public:
            _add_body(document, "（本题正在生成…）", indent=False)
            continue
        start = number if public.get("kind") == "material_group" else number + 1
        number = _render_question(document, public, start)
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()
