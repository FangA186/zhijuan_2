"""Retain only source-proven printed labels, never original question prose."""
import re

MAIN = re.compile(r'^(\s*(?:第\s*)?(\d{1,2})\s*(?:[、．]|[.](?!\d))[ \u00a0\u3000]*)')
STRUCTURAL_MARKERS = ('【分析与总结】', '【反思与交流】')
SUB = re.compile(r'^(\s*(?:(?:【分析与总结】|【反思与交流】)[ \u00a0\u3000]*)?[（(](\d{1,2})[）)][ \u00a0\u3000]*)')
PROJECT_NUMERALS = '一二三四五六七八九十'
PROJECT = re.compile(r'^(\s*【项目(['+PROJECT_NUMERALS+r'])】[ \u00a0\u3000]*)')
MAIN_ID = re.compile(r'(?:第\s*)?(\d{1,2})\s*[.、．]?\Z')
CHINESE_MAIN = re.compile(r'^(\s*([一二三四五六七八九十]{1,3})[、．][ \u00a0\u3000]*)')
CHINESE_NUMBERS = {('一二三四五六七八九'[n-1] if n<10 else
    (('一二三四五六七八九'[n//10-1] if n//10>1 else '')+'十'+('一二三四五六七八九'[n%10-1] if n%10 else ''))):str(n)
    for n in range(1,100)}
from .native_circled_selectors import PREFIX as CIRCLED, CIRCLES

SUB_ID = re.compile(r'[（(](\d{1,2})[）)]\Z')


def identity(label):
    if not isinstance(label, str):
        return None
    value = label.strip()
    chinese = CHINESE_MAIN.fullmatch(value)
    if chinese and chinese[2] in CHINESE_NUMBERS: return 'main', CHINESE_NUMBERS[chinese[2]]
    for numeral in PROJECT_NUMERALS:
        if value in {'项目'+numeral, '【项目'+numeral+'】'}:
            return 'project', numeral
    for marker in STRUCTURAL_MARKERS:
        if value.startswith(marker):
            value = value[len(marker):].lstrip()
            if SUB_ID.fullmatch(value) is None: return None
            break
    if value in CIRCLES and len(value) == 1:
        return 'circled', str(CIRCLES.index(value)+1)
    for kind, pattern in (('main', MAIN_ID), ('sub', SUB_ID)):
        match = pattern.fullmatch(value)
        if match:
            return kind, match[1]
    return None


def question_label_map(structure):
    result = {}
    def visit(question):
        owner = question.get('id')
        if owner:
            if owner in result:
                raise ValueError('NATIVE_PRINTED_LABEL_OWNER_DUPLICATE')
            result[owner] = question.get('number_label')
        for child in question.get('children', []):
            visit(child)
    for section in structure.get('sections', []):
        for question in section.get('questions', []):
            visit(question)
    return result


def preserve_question_label(source_text, selector, generated, labels):
    if not isinstance(selector, str) or not selector.endswith('/prompt/0'):
        return generated
    owner, suffix = selector.split('/', 1)
    if suffix != 'prompt/0':
        return generated
    wanted = identity(labels.get(owner))
    if wanted is None:
        return generated
    pattern = {'main': MAIN, 'sub': SUB, 'circled': CIRCLED, 'project': PROJECT}[wanted[0]]
    original = pattern.match(source_text)
    if original is None or identity(original[1]) != wanted:
        return generated
    redundant = pattern.match(generated)
    if redundant and identity(redundant[1]) == wanted and generated[redundant.end():].strip():
        generated = generated[redundant.end():]
    return original[1] + generated


def source_label_prefix(source_text, label):
    """Return a complete finite label prefix, never arbitrary marked source prose."""
    wanted = identity(label)
    if wanted is None: return ''
    pattern = {'main': MAIN, 'sub': SUB, 'circled': CIRCLED, 'project': PROJECT}[wanted[0]]
    match = pattern.match(source_text)
    return match[1] if match is not None and identity(match[1]) == wanted else ''
