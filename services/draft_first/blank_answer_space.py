"""Preserve response space without adding labels or ruled lines."""
from docx.shared import Pt
from .docx_helpers import bookmarked_paragraph


def render_blank_answer_space(document, node):
    from .blank_space_contract import blank_space_rows
    rows = blank_space_rows(node)
    if rows is None:
        return False
    for index in range(rows):
        paragraph = bookmarked_paragraph(document, node) if index == 0 else document.add_paragraph()
        paragraph.paragraph_format.line_spacing = Pt(18)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.keep_with_next = False
    return True
