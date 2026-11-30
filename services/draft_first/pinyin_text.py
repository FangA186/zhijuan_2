"""Tone-marked pinyin detection and Latin-fallback for mixed Chinese runs.

Pinyin syllables carry tone marks on vowels (``mǎn zǎi ér guī``), unlike ordinary English,
units, formulas or chemical symbols which stay in their own rendering rules. A run that
contains pinyin keeps its East-Asian face for the Chinese wrapper but renders the marked
Latin in a proportional Latin face so WPS and the PDF step do not letter-space syllables or
break a syllable across lines.
"""
import re

LATIN_FACE = 'Times New Roman'

_TONE_MARK = re.compile(
    r'[āáǎàēéěèīíǐìōóǒòūúǔùǖǘǚǜü]'
    r'|[\u0304\u0301\u030c\u0300\u0306\u0308]')


def has_pinyin(text):
    """True when a text run contains a tone-marked vowel (a pinyin syllable)."""
    return bool(text) and bool(_TONE_MARK.search(text))


def apply_latin_face(run, face=LATIN_FACE):
    """Set the Latin slots of one run's font, keeping the East-Asian slot untouched."""
    from docx.oxml.ns import qn
    fonts = run._r.get_or_add_rPr().get_or_add_rFonts()
    fonts.set(qn('w:ascii'), face)
    fonts.set(qn('w:hAnsi'), face)


def set_latin_face_on_r(run, face=LATIN_FACE):
    """Set ascii/hAnsi on a raw ``w:r`` element, creating rPr/rFonts as needed."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    rpr = run.find(qn('w:rPr'))
    if rpr is None:
        rpr = OxmlElement('w:rPr')
        run.insert(0, rpr)
    rfonts = rpr.find(qn('w:rFonts'))
    if rfonts is None:
        rfonts = OxmlElement('w:rFonts')
        rpr.append(rfonts)
    rfonts.set(qn('w:ascii'), face)
    rfonts.set(qn('w:hAnsi'), face)