"""Full-width write lines for labelled long answers and plain response rules.

A labelled answer ``答：`` or ``理由：`` starts its rule right after the prompt and extends
to the answer-area right edge; continuation lines and plain rule-only responses start from
the left edge. Rules are drawn with a native underline tab leader so Word, WPS and PDF keep
the right-edge position, and underline text is never emitted as literal characters.
"""
from docx.enum.text import WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.shared import Pt, Twips

from .blank_space_contract import blank_space_rows, long_answer_rows
from .template_geometry import column_width_twips


def _apply_rule(paragraph, width_twips, label):
    paragraph.paragraph_format.tab_stops.add_tab_stop(
        Twips(width_twips), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.LINES)
    paragraph.paragraph_format.space_before = Pt(0)
    paragraph.paragraph_format.space_after = Pt(0)
    paragraph.paragraph_format.line_spacing = Pt(22)
    paragraph.paragraph_format.keep_with_next = False
    if label:
        paragraph.add_run(label)
    paragraph.add_run('\t')


def render_long_answer(document, node):
    """Render one long answer as full-width rules; return the created paragraphs.

    Returns ``None`` when the node is not a long answer (the generic ``作答区`` marker,
    an inline short blank or mixed prose), so the caller keeps its existing handling.
    Plain rule-only answers keep the shared minimum response row count so integrity and
    writing-grid checks stay aligned with the source row contract.
    """
    rows = long_answer_rows(node)
    if rows is None:
        return None
    minimum = blank_space_rows(node)
    while len(rows) < (minimum or 0):
        rows.append({'label': None})
    from .docx_helpers import bookmarked_paragraph
    width = column_width_twips(document)
    elements = []
    for index, row in enumerate(rows):
        paragraph = (bookmarked_paragraph(document, node) if index == 0
                     else document.add_paragraph())
        _apply_rule(paragraph, width, row.get('label'))
        elements.append(paragraph._p)
    return elements