"""Source-proven numbered blanks inside a shared passage, without changing its ink."""
import re

PROMPT = re.compile(r'([^/]+)/prompt/(0|[1-9][0-9]?)\Z')
GAP = re.compile(r'[ \u00a0\u3000]{2,}(\d{1,3})[ \u00a0\u3000]{2,}')


def gap_composite(value):
    if not isinstance(value, list) or not 2 <= len(value) <= 10: return False
    matches = [PROMPT.fullmatch(s) if isinstance(s, str) else None for s in value]
    if any(m is None for m in matches) or len(set(value)) != len(value): return False
    group = matches[0][1]
    return all(m[1] == group for m in matches[::2]) and all(m[1] != group for m in matches[1::2])


def split_gaps(text):
    result, cursor = [], 0
    for match in GAP.finditer(text):
        prefix = text[cursor:match.start()]
        if not prefix.strip(): return []
        result.extend([{'source':prefix, 'number':None}, {'source':match[0], 'number':match[1]}])
        cursor = match.end()
    if not result: return []
    if text[cursor:].strip(): result.append({'source':text[cursor:], 'number':None})
    elif text[cursor:]: result[-1]['source'] += text[cursor:]
    return result


def source_gap_layout(text, selectors):
    if not gap_composite(selectors): return None
    if text.lstrip().startswith(tuple('①②③④⑤⑥⑦⑧⑨⑩')): return None
    segments = split_gaps(text)
    if not segments: return None
    if len(segments) != len(selectors): raise ValueError('NATIVE_EMBEDDED_GAP_SHAPE_INVALID')
    return segments


def render_gaps(text, selectors, consume):
    segments = source_gap_layout(text, selectors)
    result = []
    for selector, segment in zip(selectors, segments, strict=True):
        value = consume(selector, 'text')
        if segment['number']:
            if not re.fullmatch(r'[\s_＿─—﹏.．…]+', value): raise ValueError('NATIVE_EMBEDDED_GAP_PUBLIC_CONTENT_INVALID')
            result.append(segment['source'])  # Only printed number and blank whitespace.
        else:
            if re.search(r'[_＿]{2,}|[①②③④⑤⑥⑦⑧⑨⑩]',value):
                raise ValueError('NATIVE_UNDECLARED_PASSAGE_GAP')
            result.append(value)
    return ''.join(result)
