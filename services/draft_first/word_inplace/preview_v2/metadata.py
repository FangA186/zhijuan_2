"""Update the template's own header text and score-table labels in place."""
import re

from docx.oxml.ns import qn

from services.draft_first.template_header_metadata import grade_subject, unit_text
from ..render import set_paragraph_text
from ..title_text import replace_title

GRADE_SUBJECT = re.compile(r'年级')
IDENTITY = re.compile(r'班级|姓名|学号')
UNIT_CELL = re.compile(r'作业内容|考查内容|单元')
EXAM_TITLE_HINT = re.compile(r'卷|测试|练习|考试|作业|检测|测评')
SUBTITLE_HINT = re.compile(r'(?:卷|测试|练习|考试|作业|检测|测评|评价|调研|达标)$')
DURATION_RE = re.compile(r'(时量|考试时间|考试用时|答题时间|用时|时间)(\s*[：:]\s*)(\d+)(\s*分钟)')


def _text(paragraph):
    from ..inventory import own_text
    return own_text(paragraph).strip()


def _cells(table):
    return list(table.iter(qn('w:tc')))


def _cell_text(cell):
    from ..inventory import own_text
    return ''.join(own_text(paragraph) for paragraph in cell.iter(qn('w:p')))


def _set_cell_text(cell, value):
    paragraphs = [paragraph for paragraph in cell.iter(qn('w:p'))]
    if not paragraphs:
        return
    set_paragraph_text(paragraphs[0], value)
    for extra in paragraphs[1:]:
        set_paragraph_text(extra, '')


def _has_anchored_shape(paragraph):
    return (paragraph.find('.//' + qn('w:drawing')) is not None
            or paragraph.find('.//' + qn('w:pict')) is not None)


def _direct_text_nodes(paragraph):
    return [t for r in paragraph.findall(qn('w:r'))
            if r.find(qn('w:drawing')) is None and r.find(qn('w:pict')) is None
            for t in r.findall(qn('w:t'))]


def _set_header_text(paragraph, value):
    if not _has_anchored_shape(paragraph):
        set_paragraph_text(paragraph, value)
        return
    direct_t = _direct_text_nodes(paragraph)
    if direct_t:
        direct_t[0].text = value
        direct_t[0].set('{http://www.w3.org/XML/1998/namespace}space', 'preserve')
        for extra in direct_t[1:]:
            extra.text = ''


def _replace_duration(paragraph, duration_minutes):
    nodes = _direct_text_nodes(paragraph)
    full = ''.join(n.text or '' for n in nodes)
    match = DURATION_RE.search(full)
    if not match:
        return False
    start, end = match.span(3)
    replacement = str(int(duration_minutes))
    pos, placed = 0, False
    for node in nodes:
        chunk = node.text or ''
        nxt = pos + len(chunk)
        if nxt > start and pos < end:
            left = chunk[:max(0, start - pos)]
            right = chunk[max(0, end - pos):]
            node.text = (left + replacement + right) if not placed else (left + right)
            placed = True
        pos = nxt
    return placed


def _clear_or_remove_paragraph(paragraph):
    has_sect = paragraph.find('./' + qn('w:pPr') + '/' + qn('w:sectPr')) is not None
    if _has_anchored_shape(paragraph) or has_sect or paragraph.getparent() is None:
        _set_header_text(paragraph, '')
    else:
        paragraph.getparent().remove(paragraph)


def update_header(header, content, spec, document):
    """Rewrite header title/duration/unit from settings; avoid duplicate grade/subject lines."""
    grade, subject = grade_subject(spec)
    title = (content.get('title') or spec.get('title') or '').strip()
    unit = unit_text(title)
    duration = spec.get('duration_minutes')
    duration = int(duration) if isinstance(duration, (int, float)) and int(duration) > 0 else None
    title_covers_gs = bool(title and (not grade or grade in title) and (not subject or subject in title))
    evidence = {'title': title, 'grade': grade, 'subject': subject, 'unit': unit}
    title_done = False
    drop_next_subtitle = False
    original_title = ''
    for element in list(header):
        if element.tag == qn('w:p'):
            text = _text(element)
            if not text or IDENTITY.search(text):
                continue
            if duration and DURATION_RE.search(text):
                _replace_duration(element, duration)
                drop_next_subtitle = False
                continue
            if drop_next_subtitle:
                drop_next_subtitle = False
                if len(text) <= 16 and SUBTITLE_HINT.search(text) and not re.search(r'^第\s*\d+\s*部分', text):
                    _clear_or_remove_paragraph(element)
                    continue
            if GRADE_SUBJECT.search(text) and not title_done and not EXAM_TITLE_HINT.search(text):
                if title_covers_gs:
                    original_title = text
                    _set_header_text(element, title)
                    title_done = True
                    drop_next_subtitle = True
                else:
                    _set_header_text(element, (grade + subject).strip() or text)
                continue
            if not title_done and len(text) >= 4:
                original_title = text
                if _has_anchored_shape(element):
                    _set_header_text(element, title)
                else:
                    replace_title(element, title)
                title_done = True
                continue
            if GRADE_SUBJECT.search(text):
                _set_header_text(element, (grade + subject).strip() or text)
        elif element.tag == qn('w:tbl'):
            cells = _cells(element)
            for position, cell in enumerate(cells):
                if not UNIT_CELL.fullmatch(_cell_text(cell).strip()):
                    continue
                if position + 1 >= len(cells):
                    continue
                _set_cell_text(cells[position + 1], unit)
                evidence['unit_cell'] = True
    if not title_done:
        from docx.text.paragraph import Paragraph
        from docx.oxml import OxmlElement
        slot = next((element for element in header if element.tag == qn('w:p') and not _text(element)
                     and Paragraph(element, document._body).style.name in {'Title', '标题'}), None)
        if slot is None:
            slot = OxmlElement('w:p')
            document.element.body.insert(0, slot)
            header.insert(0, slot)
            styles = document.styles
            if 'Title' in styles:
                Paragraph(slot, document._body).style = styles['Title']
        replace_title(slot, title)
    evidence['source_title'] = original_title
    return evidence


def header_text(header):
    from ..inventory import own_text
    parts = []
    for element in header:
        if element.tag == qn('w:p'):
            parts.append(_text(element))
        else:
            parts.extend(_cell_text(cell).strip() for cell in _cells(element))
    return '\n'.join(part for part in parts if part)
