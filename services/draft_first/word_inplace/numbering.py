"""Resolve Word list numbering to displayed numbers without guessing text."""
from lxml import etree as ET

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
CHINESE = {'一': 1, '二': 2, '三': 3, '四': 4, '五': 5, '六': 6, '七': 7, '八': 8,
           '九': 9, '十': 10, '十一': 11, '十二': 12, '十三': 13, '十四': 14,
           '十五': 15, '十六': 16, '十七': 17, '十八': 18, '十九': 19, '二十': 20}
SUPPORTED = {'decimal', 'chineseCounting', 'chineseCountingThousand', 'none'}
NUMERAL = '一二三四五六七八九十'


def _tag(name):
    return '{%s}%s' % (W, name)


def _value(element, name, default=None):
    child = element.find(_tag(name))
    return child.get(_tag('val')) if child is not None else default


def read_definitions(xml):
    """Map numId -> single-level definition; multi-level formats stay unsupported."""
    root = ET.fromstring(xml)
    abstract = {}
    for item in root.findall(_tag('abstractNum')):
        levels = {}
        for level in item.findall(_tag('lvl')):
            index = level.get(_tag('ilvl'))
            levels[index] = {'format': _value(level, 'numFmt'),
                             'start': int(_value(level, 'start', '1') or 1),
                             'text': _value(level, 'lvlText') or ''}
        abstract[item.get(_tag('abstractNumId'))] = levels
    numbers = {}
    for item in root.findall(_tag('num')):
        num_id = item.get(_tag('numId'))
        target = _value(item, 'abstractNumId')
        override = item.find(_tag('lvlOverride'))
        base = abstract.get(target, {})
        if override is not None and override.get(_tag('ilvl')) == '0':
            start = override.find(_tag('startOverride'))
            if start is not None:
                base = {'0': {**base.get('0', {}), 'start': int(_value(start, 'val'))}}
        numbers[num_id] = base
    return numbers


def chinese_number(text):
    value = 0
    if not text:
        return None
    for char in text:
        if char not in CHINESE:
            return None
        value = CHINESE[char]
    return value or None


def paragraph_numbering(paragraph, definitions, counters):
    """Return this paragraph's list definition and displayed number, if any."""
    ppr = paragraph.find(_tag('pPr'))
    numpr = ppr.find(_tag('numPr')) if ppr is not None else None
    if numpr is None:
        return None
    num_id = numpr.find(_tag('numId'))
    if num_id is None:
        return None
    key = num_id.get(_tag('val'))
    level = numpr.find(_tag('ilvl'))
    ilvl = level.get(_tag('val')) if level is not None else '0'
    if key == '0' or key not in definitions:
        return None
    definition = definitions[key].get(ilvl)
    if definition is None or definition.get('format') not in SUPPORTED:
        return {'num_id': key, 'ilvl': ilvl, 'format': definition.get('format') if definition else None,
                'number': None, 'unsupported': True}
    counter_key = (key, ilvl)
    counters[counter_key] = counters.get(counter_key, 0) + 1
    number = definition['start'] + counters[counter_key] - 1
    return {'num_id': key, 'ilvl': ilvl, 'format': definition['format'],
            'number': number, 'lvl_text': definition['text'], 'unsupported': False}


def display_number(marker):
    if not marker or marker.get('number') is None:
        return ''
    if marker['format'] == 'decimal':
        return str(marker['number'])
    if marker['format'].startswith('chinese'):
        return _chinese(marker['number'])
    return ''


def _chinese(number):
    if 1 <= number <= 10:
        return NUMERAL[number - 1]
    if 11 <= number <= 19:
        return '十' + NUMERAL[number - 11]
    if 20 <= number <= 99:
        tens, ones = divmod(number, 10)
        return NUMERAL[tens - 1] + '十' + (NUMERAL[ones - 1] if ones else '')
    return ''
