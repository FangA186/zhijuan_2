"""Functional paragraph roles from template regions and current content lines.

One question is not one style: section heading, reading subheading, article title, body
paragraphs, question stems, continuation lines, options and answer rules each take the
template prototype of the same function.
"""
import re

from ..inventory import own_text

QUESTION = re.compile(r'^\s*\d{1,2}[．.、]')
SUBQUESTION = re.compile(r'^\s*(?:[（(]\d+[)）]|①|②|③|④|⑤)')
OPTION = re.compile(r'^\s*[A-H][．.、)）]')
RULE = re.compile(r'^[\s_＿─—-]{3,}$')
UNDERSCORE = re.compile(r'[_＿]{3,}')
SUBHEADING = re.compile(r'^\s*（[一二三四五六七八九十]+）')
SENTENCE_END = re.compile(r'[。！？：；]')
CJK = re.compile(r'[\u4e00-\u9fff]')
GROUP_WORD = re.compile(r'阅读|理解|材料|课文|片段|习作|交流|表达')


def text(paragraph):
    return own_text(paragraph).strip()


def alignment(paragraph):
    from docx.oxml.ns import qn
    ppr = paragraph.find(qn('w:pPr'))
    found = ppr.find(qn('w:jc')) if ppr is not None else None
    return found.get(qn('w:val')) if found is not None else None


def has_object(paragraph):
    tags = {node.tag.rsplit('}', 1)[-1] for node in paragraph.iter()}
    return bool(tags & {'drawing', 'imagedata', 'blip', 'object'})


def classify(paragraph):
    """Role of one template paragraph: stem, subquestion, option, rule, blank, title, subheading, body."""
    if has_object(paragraph):
        return 'image'
    value = text(paragraph)
    if not value:
        return 'blank'
    if RULE.fullmatch(value):
        return 'rule'
    if OPTION.match(value):
        return 'option'
    if SUBHEADING.match(value) and len(value) <= 30:
        return 'subheading'
    if SUBQUESTION.match(value):
        return 'subquestion'
    if QUESTION.match(value):
        return 'stem'
    if alignment(paragraph) == 'center' and len(value) <= 24:
        return 'title'
    return 'body'


def prototypes(paragraphs):
    """First prototype per role; later equal-role paragraphs only fill missing roles."""
    from ..styles import _proto
    found = {}
    for paragraph in paragraphs:
        role = classify(paragraph)
        if role in found:
            continue
        prototype = _proto(paragraph)
        prototype['text'] = text(paragraph)
        found[role] = prototype
    return found


def choose(found, role, fallback=None):
    value = found.get(role)
    if value:
        return value
    return found.get(fallback) if fallback else None


def answer_role(found):
    """Template answer presentation: visible rule lines, modest blank rows, or none."""
    if found.get('rule'):
        return 'rule'
    if found.get('blank'):
        return 'blank'
    return None


def rule_length(found):
    """Visible underscore length to reuse for a template rule line (never its old label)."""
    prototype = found.get('rule') or {}
    sample = prototype.get('text') or ''
    counts = [len(match.group(0)) for match in UNDERSCORE.finditer(sample)]
    return max(counts) if counts else 30


def material_roles(lines):
    """Role per material line: subheading, centred article title, then body paragraphs."""
    result = []
    for position, line in enumerate(lines):
        clean = line.strip()
        if not clean:
            result.append('blank')
            continue
        if clean.startswith('|'):
            result.append('table')
            continue
        if SUBHEADING.match(clean) and len(clean) <= 30:
            result.append('subheading')
            continue
        looks_title = (0 < len(CJK.findall(clean)) <= 22 and not SENTENCE_END.search(clean)
                       and not OPTION.match(clean) and not QUESTION.match(clean))
        previous = result[-1] if result else None
        if looks_title and previous in {'subheading'}:
            result.append('title')
            continue
        result.append('body')
    return result


def reading_volume(texts):
    """Paragraph count and Chinese body characters for one material, excluding headings."""
    paragraphs = 0
    characters = 0
    for value in texts:
        clean = value.strip()
        if not clean or clean.startswith('|') or SUBHEADING.match(clean):
            continue
        if len(CJK.findall(clean)) <= 22 and not SENTENCE_END.search(clean):
            continue
        paragraphs += 1
        characters += len(CJK.findall(clean))
    return {'paragraphs': paragraphs, 'characters': characters}
