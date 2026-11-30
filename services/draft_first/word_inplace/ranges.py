"""Trusted section and question spans from source numbering, not string offsets."""
import re

QUESTION = re.compile(r'^\s*(\d{1,2})\s*[．.、]\s*(?=\S|$)')
HEADING = re.compile(r'^\s*([一二三四五六七八九十]+)\s*、\s*')


class SpanError(ValueError):
    pass


def _marker(index, paragraph_id):
    paragraph = index['paragraphs'].get(paragraph_id) or {}
    marker = paragraph.get('marker') or {}
    return marker if marker.get('number') is not None else None


def classify(block, index):
    """Return ('heading', n) / ('question', n) / (None, None) for a top paragraph."""
    if block['kind'] != 'paragraph' or not block['paragraph_ids']:
        return None, None
    text = block['texts'][0] if block['texts'] else ''
    heading = HEADING.match(text)
    if heading:
        return 'heading', _chinese(heading.group(1))
    marker = _marker(index, block['paragraph_ids'][0])
    if marker and str(marker.get('format', '')).startswith('chinese'):
        return 'heading', marker['number']
    question = QUESTION.match(text)
    if question:
        return 'question', int(question.group(1))
    if marker and marker.get('format') == 'decimal':
        return 'question', marker['number']
    return None, None


def _chinese(text):
    from .numbering import chinese_number
    number = chinese_number(text)
    if number is None:
        raise SpanError('无法解析中文大题序号：' + text)
    return number


def section_spans(index, content):
    """Group blocks into heading preamble, question spans and unsupported entries."""
    blocks = index['blocks']
    roots = sorted((n for n in content['nodes'] if n['kind'] == 'section' and n['parent_id'] is None),
                   key=lambda n: (n['order'], n['node_id']))
    headings, unsupported = [], []
    for position, block in enumerate(blocks):
        kind, number = classify(block, index)
        if kind == 'heading':
            headings.append((position, number, block))
        elif kind == 'question' and any(position < start for start, _, _ in headings):
            unsupported.append({'block_id': block['block_id'],
                                'reason': '题号出现在首个大题标题之前，无法归属'})
    if len(headings) != len(roots):
        raise SpanError(f'源卷大题 {len(headings)} 个与当前章节 {len(roots)} 个不一致')
    sections = []
    for order, (position, number, block) in enumerate(headings):
        end = headings[order + 1][0] if order + 1 < len(headings) else len(blocks)
        region = list(range(position + 1, end))
        starts = [(pos, classify(blocks[pos], index)[1]) for pos in region
                  if classify(blocks[pos], index)[0] == 'question']
        if order and number != (sections[-1]['heading_number'] + 1):
            raise SpanError(f'{block["block_id"]}: 大题序号不连续')
        questions = sorted((n for n in content['nodes'] if n['kind'] == 'question'
                            and n['parent_id'] == roots[order]['node_id']),
                           key=lambda n: (n['order'], n['node_id']))
        base = 1 + sum(len(section['questions']) for section in sections)
        expected = list(range(base, base + len(questions)))
        if len(starts) != len(questions):
            raise SpanError(f'源卷第{order + 1}大题检出 {len(starts)} 个题号，'
                            f'当前内容同一章节有 {len(questions)} 题')
        if [n for _, n in starts] != expected:
            raise SpanError(f'源卷第{order + 1}大题题号不连续：{starts}')
        ranges = []
        for index_in_region, (start, number_value) in enumerate(starts):
            stop = starts[index_in_region + 1][0] if index_in_region + 1 < len(starts) else end
            if stop <= start:
                raise SpanError('题组范围为空')
            ranges.append({'node_id': questions[index_in_region]['node_id'],
                           'number': number_value,
                           'block_ids': [blocks[pos]['block_id'] for pos in range(start, stop)]})
        preamble = [blocks[pos]['block_id'] for pos in region if starts and pos < starts[0][0]]
        sections.append({'node_id': roots[order]['node_id'], 'heading_block_id': block['block_id'],
                         'heading_number': number, 'heading_paragraph_id': block['paragraph_ids'][0],
                         'preamble_block_ids': preamble, 'questions': ranges})
    if unsupported:
        raise SpanError('；'.join(item['reason'] for item in unsupported))
    return {'sections': sections, 'heading_numbers': [number for _, number, _ in headings]}
