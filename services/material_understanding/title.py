"""Suggest a paper title using the teacher's selected textbook scope."""
import re

UNIT = re.compile(r'第\s*([〇零一二三四五六七八九十百两\d]+)\s*单元')


def scope_label(nodes):
    labels = []
    for node in nodes:
        label = (node.get('title') or '').strip()
        if label:
            labels.append(label + ('（选读）' if node.get('selection') == 'partial' else ''))
    units = [UNIT.fullmatch(label) for label in labels]
    if units and all(units):
        return '第' + '、'.join(unit[1] for unit in units) + '单元'
    return '、'.join(labels)


def suggested_title(selection):
    parts = []
    prefixes = []
    for book in (selection or {}).get('textbooks', []):
        dims = book.get('dims') or {}
        grade, term, subject = [(dims.get(key) or {}).get('name') or ''
                                for key in ('zxxnj', 'zxxcc', 'zxxxk')]
        if not grade or not subject:
            return ''
        prefix = grade + term + subject
        scope = scope_label(book.get('selected_units') or [])
        parts.append(prefix + scope)
        prefixes.append(prefix)
    if not parts:
        return ''
    title = '、'.join(dict.fromkeys(parts)) + '练习卷'
    if len(title) <= 100:
        return title
    shorter = '、'.join(dict.fromkeys(prefixes)) + '综合练习卷'
    return shorter if len(shorter) <= 100 else '综合练习卷'


def prefill_title(values, session):
    """Keep specified titles; replace a clearly different grade from an older template."""
    books = session['state'].get('curriculum_selection') or {}
    current = (values.get('title') or '').strip()
    if current:
        grades = {((book.get('dims') or {}).get('zxxnj') or {}).get('name')
                  for book in books.get('textbooks', [])}
        named = set(re.findall(r'[一二三四五六七八九十]+年级|高[一二三]', current))
        if not named or not grades or None in grades or named <= grades:
            return None
        if any(current in (m.get('text') or '') for m in session.get('messages', []) if m.get('role') == 'user'):
            return None
    return suggested_title(books)
