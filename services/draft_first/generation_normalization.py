"""Deterministic whitelist normalization for authored draft candidates."""
from copy import deepcopy
import re

from .validation import _PRIVATE_TEXT

_PROTECTED_REFS = ('reference-section:', 'reference-question:', 'planned-question:')
_OPTIONS_RE = re.compile(r'(?m)(?:^|\s)[AＡ][.．、)）].*(?:^|\s)[BＢ][.．、)）]', re.DOTALL)
_HEADER_OR_NOTICE_RE = re.compile(
    r'班级|姓名|学号|考号|准考证|座位号|学校|得分|批改人|阅卷人|作业内容|命题人|'
    r'注意事项|作答说明|答题须知|考试须知|温馨提示|本卷共|本试卷|考试时间|考试时长|满分|'
    r'请在答题卡|请将答案|请认真审题|书写工整|字迹工整|独立完成|亲爱的同学们|小朋友们'
)


def _compact(text):
    return re.sub(r'[\s\W_]+', '', text or '', flags=re.UNICODE).casefold()


def _is_top_header_or_notice(node, title, parent_ids):
    if not isinstance(node, dict):
        return False
    if node.get('parent_id') is not None or node.get('kind') != 'paragraph':
        return False
    if node.get('node_id') in parent_ids or node.get('asset') is not None:
        return False
    refs = node.get('source_refs')
    if not isinstance(refs, list) or any(isinstance(r, str) and r.startswith(_PROTECTED_REFS) for r in refs):
        return False
    text = (node.get('text') or '').strip()
    if _PRIVATE_TEXT.search(text):
        return False
    if not text:
        return True
    if len(text) > 400 or _OPTIONS_RE.search(text):
        return False
    if _HEADER_OR_NOTICE_RE.search(text):
        return True
    norm_text, norm_title = _compact(text), _compact(title)
    if norm_title and len(text) <= 80:
        if norm_text == norm_title or norm_title in norm_text or (len(norm_text) >= 8 and norm_text in norm_title):
            return True
    return False


def normalize_authored_candidate(raw, *, has_template=False):
    """Strip safe top-level header/notice paragraphs without inventing structure.

    Stripped entries are archived in ``stripped_top_notes`` and never appended into
    ``section`` nodes so they cannot duplicate template headers or ``DEV-33`` rules.
    """
    del has_template
    doc = deepcopy(raw)
    if not isinstance(doc, dict) or not isinstance(doc.get('nodes'), list):
        return doc, []
    nodes = doc['nodes']
    sections = [n for n in nodes if isinstance(n, dict) and n.get('parent_id') is None and n.get('kind') == 'section']
    if not sections:
        return doc, []
    parent_ids = {n.get('parent_id') for n in nodes if isinstance(n, dict) and n.get('parent_id') is not None}
    title = doc.get('title') if isinstance(doc.get('title'), str) else ''
    kept, stripped = [], []
    for node in nodes:
        if _is_top_header_or_notice(node, title, parent_ids):
            stripped.append({
                'node_id': node.get('node_id'),
                'kind': 'paragraph',
                'reason': 'top_level_header_or_notice',
                'text_preview': (node.get('text') or '').strip()[:120],
            })
        else:
            kept.append(node)
    if not stripped:
        return doc, []
    section_orders = [s.get('order') for s in sections]
    unique_orders = (
        all(isinstance(o, int) and not isinstance(o, bool) for o in section_orders)
        and len(set(section_orders)) == len(section_orders)
    )
    if unique_orders:
        ordered_secs = sorted(
            (n for n in kept if n.get('parent_id') is None and n.get('kind') == 'section'),
            key=lambda n: (n['order'], n.get('node_id') or ''),
        )
        for index, sec in enumerate(ordered_secs):
            sec['order'] = index
    doc['nodes'] = kept
    return doc, stripped
