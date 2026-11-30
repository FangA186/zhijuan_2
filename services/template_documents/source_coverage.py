"""Check rendered DOCX text against its physical OOXML, never infer exam structure."""
from collections import Counter
import io
import re
import xml.etree.ElementTree as ET
import zipfile

from pypdf import PdfReader

WORD = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
MATH = '{http://schemas.openxmlformats.org/officeDocument/2006/math}'


def _paragraph_text(node, root=True):
    if not root and node.tag == WORD + 'p':
        return ''  # Nested textboxes have their own paragraph; do not count them twice.
    if node.tag in {WORD + 't', MATH + 't'}:
        return node.text or ''
    if node.tag == WORD + 'tab':
        return '\t'
    if node.tag in {WORD + 'br', WORD + 'cr'}:
        return '\n'
    return ''.join(_paragraph_text(child, False) for child in node)


def _characters(text):
    return Counter(re.findall(r'[\w]', text.casefold()))


def docx_coverage(data: bytes, pdf: bytes):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        root = ET.fromstring(archive.read('word/document.xml'))
    paragraphs = [(index, _paragraph_text(node).strip())
                  for index, node in enumerate(root.iter(WORD + 'p'), 1)]
    rendered = '\n'.join(page.extract_text() or '' for page in PdfReader(io.BytesIO(pdf)).pages)
    original = ''.join(text for _, text in paragraphs)
    expected, actual = _characters(original), _characters(rendered)
    count = sum(expected.values())
    fraction = sum((expected & actual).values()) / count if count else 1.0
    # Converter success alone is insufficient: missing fonts can create a valid but
    # empty PDF. Partial gaps (math fonts, symbol runs, text boxes) must not block a
    # structure parse: the DOCX XML stays the authoritative text source, so they are
    # reported as a warning the teacher can see instead of a hard stop.
    if count >= 20 and fraction < .5:
        raise RuntimeError(f'DOCX转换正文覆盖仅{fraction:.1%}，可能缺少字体；已阻止不完整解析')
    warning = None
    if count >= 20 and fraction < .98:
        warning = f'DOCX转换后正文覆盖{fraction:.1%}，部分字符未在版式中出现；已用 DOCX 文本解析，版式需复核'
    missing = expected - actual
    supplements = []
    for index, text in paragraphs:
        if text and missing & _characters(text):
            supplements.append((index, text))
            missing -= _characters(text)
    return {'original_character_count': count, 'rendered_character_count': sum(actual.values()),
            'text_coverage': fraction, 'supplements': supplements, 'warning': warning}
