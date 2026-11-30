"""Detect and update public header metadata in place, preserving source phrasing."""
import re
from .safety import classify_text

SUMMARY = re.compile(r'全卷|满分|考试用时|共\d+页')
DURATION = re.compile(r'^考试时间[：:]\s*\d+\s*分钟')
PARTS = ('全卷', '共', '页', '满分', '考试用时', '考试时间')
CN = {'1': '一', '2': '二', '3': '三', '4': '四', '5': '五', '6': '六',
      '7': '七', '8': '八', '9': '九', '10': '十'}


def _field(kind, block):
    return {'field': kind, 'block_id': block['block_id'],
            'paragraph_id': block['paragraph_ids'][0],
            'source_text': block['texts'][0] if block['texts'] else ''}


def detect(index, content, *, paper_only=False):
    """Classify every header block; unknown visible text is reported, never dropped."""
    blocks = index['blocks']
    first_heading = next((i for i, block in enumerate(blocks)
                          if _is_heading(block, index)), len(blocks))
    fields, unsupported = [], []
    for position in range(first_heading):
        block = blocks[position]
        if block['kind'] != 'paragraph':
            unsupported.append({'block_id': block['block_id'], 'reason': '卷头含非段落对象'})
            continue
        text = (block['texts'][0] if block['texts'] else '').strip()
        if classify_text([text])[:2] == ('preserve', 'label'):
            continue
        if paper_only:
            from .safety import INSTRUCTION
            if INSTRUCTION.fullmatch(text):
                continue
        if not text:
            fields.append(_field('blank', block))
            continue
        if '命题人' in text or '出题人' in text:
            fields.append(_field('author', block))
        elif SUMMARY.search(text) and ('页' in text or '用时' in text or '时间' in text):
            fields.append(_field('summary', block))
        elif DURATION.match(text):
            fields.append(_field('duration', block))
        elif not [f for f in fields if f['field'] in {'title', 'title_suffix'}]:
            fields.append(_field('title', block))
        elif len(text) <= 20 and [f for f in fields if f['field'] == 'title_suffix'] == []:
            fields.append(_field('title_suffix', block))
        else:
            unsupported.append({'block_id': block['block_id'],
                                'reason': '卷头文字无法确定归属：' + text[:40]})
    if not [f for f in fields if f['field'] == 'title']:
        unsupported.append({'block_id': blocks[0]['block_id'] if blocks else '-',
                            'reason': '未识别到卷头标题'})
    return {'fields': fields, 'unsupported': unsupported}


def _is_heading(block, index):
    from .ranges import classify
    return classify(block, index)[0] == 'heading'


def summary_text(source_text, counts, *, maximum_x100, duration_minutes, pages_pending=True):
    """Rewrite only the numbers Word cannot know yet; keep the source sentence."""
    text = source_text
    replaced = []
    value, count = _sub(r'全卷[^，,；;]{0,4}个?大题',
                        f'全卷{CN.get(str(counts["sections"]), counts["sections"])}个大题', text)
    if count:
        text, replaced = value, replaced + ['sections']

    text, hits = _sub(r'共\s*\d+\s*个小题', f'共{counts["questions"]}个小题', text)
    replaced += ['questions'] * hits
    if pages_pending:
        text, hits = _sub(r'共\s*\d+\s*页', '共页数待核对', text)
        replaced += ['pages'] * hits
    if maximum_x100 is None:
        text, hits = _sub(r'满分\s*\d+(?:\.\d+)?\s*分', '满分待评分', text)
    else:
        text, hits = _sub(r'满分\s*\d+(?:\.\d+)?\s*分',
                          f'满分{maximum_x100 / 100:g}分', text)
    replaced += ['maximum'] * hits
    if duration_minutes is not None:
        text, hits = _sub(r'考试用时\s*\d+\s*分钟', f'考试用时{duration_minutes}分钟', text)
        replaced += ['duration'] * hits
    return text, replaced


def _sub(pattern, value, text):
    result, hits = re.subn(pattern, value, text, count=1)
    return (result, 1) if hits else (text, 0)


def author_value(source_text):
    """Second source fact must not be silently reused as the new paper author."""
    return {'action': 'clear', 'source_text': source_text,
            'value': '命题人：________', 'adopted': False,
            'notice': '来源署名尚未沿用；如需保留请显式选择'}
