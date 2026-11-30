"""Render literal response rules as full-width Word borders without line wrapping."""
import re
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from .docx_helpers import bookmarked_paragraph

RULE = re.compile(r'^\s*[_＿─—]{3,}\s*$')


def render_response_rules(document, node):
    from .answer_lines import render_long_answer
    if render_long_answer(document, node) is not None:
        return True
    from .blank_answer_space import render_blank_answer_space
    if render_blank_answer_space(document, node):
        return True
    lines = node.get('text', '').splitlines()
    if not any(RULE.fullmatch(line) for line in lines):
        if not node.get('text', '').strip():
            return False
        paragraph = bookmarked_paragraph(document, node, node['text'])
        paragraph.paragraph_format.keep_together = len(lines) <= 4
        return True
    # Mixed numbered blanks retain their literal text; only whole rule lines are
    # equivalent to a full-width answer border. No words or response rows are lost.
    paragraph = bookmarked_paragraph(document, node)
    used = False
    for line in lines:
        if used:
            paragraph = document.add_paragraph()
        used = True
        if not RULE.fullmatch(line):
            paragraph.add_run(line)
            paragraph.paragraph_format.keep_with_next = True
            continue
        props = paragraph._p.get_or_add_pPr()
        borders = OxmlElement('w:pBdr')
        bottom = OxmlElement('w:bottom')
        for key, value in [('val','single'),('sz','4'),('space','0'),('color','000000')]:
            bottom.set(qn('w:'+key),value)
        from copy import deepcopy
        between = deepcopy(bottom); between.tag = qn('w:between')
        borders.append(bottom); borders.append(between); props.append(borders)
        paragraph.paragraph_format.space_before = Pt(0)
        paragraph.paragraph_format.space_after = Pt(0)
        paragraph.paragraph_format.line_spacing = Pt(22)
        paragraph.paragraph_format.keep_with_next = False
        paragraph.paragraph_format.keep_together = False
    return True
