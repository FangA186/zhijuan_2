"""Detect where a template question carries its score marker, to place the new label.

Only the question's own numbered stem (or subquestion) paragraph is inspected. Prose like
``得了6分``, ``每题2分``, section subtotals and score-table cells never qualify, so they do
not influence placement.
"""
import re

from docx.oxml.ns import qn

NUMBER = re.compile(r'^\s*\d{1,3}\s*[．.、]\s*')
SCORE_END = re.compile(r'[（(]\s*\d{1,3}\s*分\s*[)）]\s*$')
SCORE_START = re.compile(r'^\s*[（(]\s*\d{1,3}\s*分\s*[)）]')


def score_position(text):
    """Return ``'end'``, ``'start'`` or ``None`` for one source stem line."""
    value = (text or '').strip()
    if not value:
        return None
    if SCORE_END.search(value):
        return 'end'
    rest = NUMBER.sub('', value, count=1).lstrip()
    if SCORE_START.match(rest):
        return 'start'
    return None


def score_position_from_paragraphs(paragraphs):
    """Detect the position from a question's source paragraphs (``w:p`` elements or str)."""
    from services.draft_first.word_inplace.inventory import own_text
    for paragraph in paragraphs:
        text = paragraph if isinstance(paragraph, str) else own_text(paragraph)
        if not NUMBER.match(text.strip()):
            continue
        position = score_position(text)
        if position:
            return position
    return None


def flatten_paragraphs(elements):
    """Body children (paragraphs or tables) become a flat list of ``w:p`` elements."""
    result = []
    for element in elements:
        if element.tag == qn('w:p'):
            result.append(element)
        else:
            result.extend(element.iter(qn('w:p')))
    return result


def detect_score_positions(document, blocks, sections):
    """Record each matched question's template score position on the document."""
    positions = {}
    for section in sections:
        for question in section['questions']:
            span = [blocks[block_id] for block_id in question['block_ids']]
            position = score_position_from_paragraphs(flatten_paragraphs(span))
            if position:
                positions[question['node_id']] = position
    document._score_positions = positions


def number_prefix(number, kind):
    """ASCII question number plus exactly one half-width space, or '' for none."""
    if not number:
        return ''
    if kind == 'question':
        prefix = str(number) + '.'
    else:
        prefix = str(number).translate(str.maketrans({'（': '(', '）': ')', '．': '.', '、': '.'}))
    return prefix.rstrip() + ' '


def strip_duplicate_number(body, number, kind):
    """Remove an identical leading question/subquestion number already present in node text."""
    text = (body or '').lstrip()
    num = str(number or '').strip()
    if not text or not num:
        return text
    if kind == 'question':
        core = num.rstrip('.．、')
        pattern = rf'^(?:第\s*{re.escape(core)}\s*题|{re.escape(core)}\s*[.．、)）])\s*'
        return re.sub(pattern, '', text, count=1)
    if kind == 'subquestion':
        norm = num.translate(str.maketrans({'（': '(', '）': ')', '．': '.', '、': '.'}))
        inner = norm.strip('()').rstrip('.')
        pattern = rf'^(?:[（(]\s*{re.escape(inner)}\s*[)）]|{re.escape(inner)}\s*[.．、)）])\s*'
        return re.sub(pattern, '', text, count=1)
    return text


def assemble_inplace_text(number, kind, node_text, label, position):
    """Number + stem + score label, placing the score where the template placed it."""
    prefix = number_prefix(number, kind)
    body = strip_duplicate_number(node_text, number, kind)
    if label and kind == 'question' and position == 'end':
        first, sep, rest = body.partition('\n')
        return prefix + first + label + (sep + rest if sep else '')
    return prefix + label + body