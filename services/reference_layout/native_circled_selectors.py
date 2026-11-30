"""Finite prompt composites proven by consecutive source circled labels only."""
import re

PROMPT = re.compile(r'([^/]+)/prompt/(0|[1-9][0-9]?)\Z')
CIRCLES = '①②③④⑤⑥⑦⑧⑨⑩'
MARK = re.compile('['+CIRCLES+']')
PREFIX = re.compile(r'^(\s*(['+CIRCLES+r'])[ \u00a0\u3000]*)')
RULE = re.compile(r'[ \u00a0\u3000_＿─—━﹏…⋯.．。·]*\Z')


def prompt_composite(selector):
    return (isinstance(selector, list) and 2 <= len(selector) <= 10
            and all(isinstance(s, str) and PROMPT.fullmatch(s) for s in selector)
            and len(set(selector)) == len(selector))


def source_circled_layout(text, selector):
    from .native_embedded_gaps import source_gap_layout
    if source_gap_layout(text, selector) is not None: return None
    if not prompt_composite(selector): return None
    labels = list(MARK.finditer(text))
    if len(labels) != len(selector) or not labels or text[:labels[0].start()].strip():
        raise ValueError('NATIVE_CIRCLED_SOURCE_LABELS_INVALID')
    ordinals = [CIRCLES.index(label[0]) for label in labels]
    if ordinals != list(range(ordinals[0], ordinals[0]+len(labels))):
        raise ValueError('NATIVE_CIRCLED_SOURCE_ORDER_INVALID')
    result = []
    for i, label in enumerate(labels):
        end = labels[i+1].start() if i+1 < len(labels) else len(text)
        raw = text[(0 if i == 0 else label.start()):end]
        prefix = PREFIX.match(raw)
        suffix = RULE.search(raw[prefix.end():])[0]
        body = raw[prefix.end():len(raw)-len(suffix)] if suffix else raw[prefix.end():]
        if not body.strip() or not re.search(r'[\w\u4e00-\u9fff]', body):
            raise ValueError('NATIVE_CIRCLED_SOURCE_CONTENT_INVALID')
        result.append({'source': raw, 'prefix': prefix[1], 'suffix': suffix})
    return result


def render_circled(text, selector, consume, roles=None, numbered=None, question_labels=None):
    from .native_numbering_roles import render_numbering_role
    from .native_printed_labels import identity
    layout = source_circled_layout(text, selector)
    if layout is None: raise ValueError('NATIVE_CIRCLED_SELECTOR_INVALID')
    result = []
    for atom, segment in zip(selector, layout, strict=True):
        role = {'role': 'circled', 'label_owner_id': atom.split('/')[0],
                'identity': ['circled', str(CIRCLES.index(PREFIX.match(segment['source'])[2])+1)],
                'source_prefix': segment['prefix']}
        labels = question_labels or {}
        owner = atom.split('/')[0]
        if owner in labels and identity(labels[owner]) != tuple(role['identity']):
            raise ValueError('NATIVE_CIRCLED_LABEL_OWNER_MISMATCH')
        if roles is not None and atom in roles:
            if roles[atom] != role: raise ValueError('NATIVE_CIRCLED_NUMBERING_ROLE_CHANGED')
            if numbered is not None: numbered.add(atom)
        generated = render_numbering_role(segment['source'], consume(atom, 'text'), role)
        result.append(generated + segment['suffix'])
    return ''.join(result)
