"""Whole-part section captions: exact confirmed name and finite score-description grammar."""
import re

PREFIX = re.compile(r'^([一二三四五六七八九十]+|\d{1,2})[、．.]\s*')
NUMBER = r'\d{1,3}(?:\.\d{1,2})?'
RANGE = r'\d{1,3}(?:\s*[-—–－～~至\u00ad]{1,2}\s*\d{1,3})?'
TERMS = [re.compile(pattern + r'\Z') for pattern in (
    r'本大题(?:包括|包含|共|含)\s*\d{1,3}\s*个?小?题',
    r'(?:每题|每小题|每空|每小问)\s*' + NUMBER + r'\s*分',
    r'第\s*' + RANGE + r'\s*题\s*各?\s*' + NUMBER + r'\s*分',
    r'(?:文字或符号表达式|文字表达式|符号表达式)\s*' + NUMBER + r'\s*分',
    r'在每小题给出的四个选项中',
    r'只有一项符合题目要求',
    r'除特别注明外',
    r'(?:共|合计|总计)\s*' + NUMBER + r'\s*分')]


def source_section_part(fulltext, sectiontitle, expected_index=None):
    if not isinstance(fulltext, str) or not isinstance(sectiontitle, str) or len(fulltext) > 400:
        return False
    text, title = fulltext.strip(), sectiontitle.strip()
    if not title or len(title) > 80: return False
    before, expected = PREFIX.match(text), PREFIX.match(title)
    if expected:
        if not before or before[1] != expected[1]: return False
        title = title[expected.end():]
    elif before and expected_index is not None:
        labels = {1: '一', 2: '二', 3: '三', 4: '四', 5: '五', 6: '六',
                  7: '七', 8: '八', 9: '九', 10: '十'}
        if before[1] not in {str(expected_index), labels.get(expected_index)}: return False
    if before: text = text[before.end():]
    if not text.startswith(title): return False
    suffix = text[len(title):].strip().rstrip('。')
    if not suffix: return True
    suffix = suffix.lstrip(':：').strip()
    if suffix.startswith(('（', '(')):
        closing = '）' if suffix[0] == '（' else ')'
        if not suffix.endswith(closing): return False
        suffix = suffix[1:-1].strip()
    tokens = [token.strip() for token in re.split(r'[，,；;。]', suffix) if token.strip()]
    if not 1 <= len(tokens) <= 16: return False
    return all(any(pattern.fullmatch(token) for pattern in TERMS) for token in tokens)


def section_context(text, structure):
    matches = [section for index, section in enumerate(structure.get('sections') or [], 1)
        if source_section_part(text, section.get('title'), index)]
    if len(matches) > 1: raise ValueError('NATIVE_SECTION_CONTEXT_AMBIGUOUS')
    return ('context/section/' + matches[0]['id'] + '/title', {}) if matches else None
