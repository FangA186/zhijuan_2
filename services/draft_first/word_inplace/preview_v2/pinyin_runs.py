"""Style only tone-marked Latin words in newly written template paragraphs."""
import re
from copy import deepcopy

from docx.oxml.ns import qn
from docx.text.run import Run
from services.draft_first.pinyin_text import has_pinyin, LATIN_FACE

# Include combining marks, apostrophes within syllables, and capitalized pinyin.
_LETTERS = r"A-Za-zÀ-ÖØ-öø-ÿĀ-žǍ-ǜ\u0300-\u036f"
_WORD = re.compile(fr"[{_LETTERS}]+(?:['’][{_LETTERS}]+)*")
_SPACE = '{http://www.w3.org/XML/1998/namespace}space'


def format_generated_pinyin(paragraph):
    for original in paragraph.findall(qn('w:r')):
        # Never split or copy field codes, drawings, bookmarks, or breaks.
        texts = original.findall(qn('w:t'))
        if len(texts) != 1 or any(child.tag not in {qn('w:rPr'), qn('w:t')} for child in original):
            continue
        value = texts[0].text or ''
        spans = []
        for word in _WORD.finditer(value):
            if not has_pinyin(word[0].lower()):
                continue
            if spans and value[spans[-1][1]:word.start()] == ' ':
                spans[-1] = (spans[-1][0], word.end())
            else:
                spans.append(word.span())
        if not spans:
            continue
        start = 0
        for left, right in spans:
            _piece(original, value[start:left], pinyin=False)
            _piece(original, value[left:right], pinyin=True)
            start = right
        _piece(original, value[start:], pinyin=False)
        paragraph.remove(original)


def _piece(original, value, *, pinyin):
    if not value:
        return
    clone = deepcopy(original)
    node = clone.find(qn('w:t'))
    node.text = value
    if value[:1].isspace() or value[-1:].isspace():
        node.set(_SPACE, 'preserve')
    if pinyin:
        run = Run(clone, None)
        fonts = clone.get_or_add_rPr().get_or_add_rFonts()
        for slot in ('ascii', 'hAnsi', 'eastAsia'):
            fonts.attrib.pop(qn('w:' + slot + 'Theme'), None)
            fonts.set(qn('w:' + slot), LATIN_FACE)
        run.font.no_proof = True
    original.addprevious(clone)
