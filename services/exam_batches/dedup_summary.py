"""Public-only prior-paper avoidance summary for sequential A/B generation.

Never reads or forwards private answers, scoring keys or blind-solver outputs.
"""
import hashlib
import re

_NUM_PREFIX_RE = re.compile(r'^\s*(?:第?\s*[0-9一二三四五六七八九十百]+\s*[题、.．)）:：]\s*)+')
_PUNCT_WS_RE = re.compile(r'[\s\u3000，。！？、；：“”‘’"\'()（）\[\]【】《》.,!?;:：\-—_]+')
_PUBLIC_NODE_KINDS = {'question', 'subquestion', 'paragraph', 'option', 'shared_material'}


def normalize_public_text(text: str) -> str:
    stripped = _NUM_PREFIX_RE.sub('', str(text or '').strip())
    return _PUNCT_WS_RE.sub('', stripped).casefold()


def text_fingerprint(text: str) -> str:
    norm = normalize_public_text(text)
    return hashlib.sha256(norm.encode('utf-8')).hexdigest()[:16] if norm else ''


def extract_public_questions(document: dict | None) -> list[dict]:
    """Extract ordered public question blocks (stem + options) from a draft content document."""
    if not isinstance(document, dict):
        return []
    nodes = [n for n in (document.get('nodes') or []) if isinstance(n, dict) and n.get('kind') in _PUBLIC_NODE_KINDS]
    by_parent: dict[str | None, list[dict]] = {}
    for node in nodes:
        by_parent.setdefault(node.get('parent_id'), []).append(node)
    for children in by_parent.values():
        children.sort(key=lambda n: n.get('order', 0))

    questions = [n for n in nodes if n.get('kind') == 'question']
    questions.sort(key=lambda n: (str(n.get('parent_id') or ''), n.get('order', 0)))
    result = []
    for idx, q in enumerate(questions):
        parts = [str(q.get('text') or '').strip()]
        for child in by_parent.get(q.get('node_id'), []):
            if child.get('kind') in {'paragraph', 'option', 'subquestion'}:
                t = str(child.get('text') or '').strip()
                if t:
                    parts.append(t)
        full_text = ' '.join(p for p in parts if p)
        result.append({
            'index': idx,
            'node_id': q.get('node_id'),
            'number_label': q.get('number_label') or str(idx + 1),
            'text': full_text,
            'normalized': normalize_public_text(full_text),
            'fingerprint': text_fingerprint(full_text),
            'char_len': len(normalize_public_text(full_text)),
        })
    return result


def build_prior_public_avoidance(conn, run_id: str, current_position: int,
                                 shared_materials: list | None = None, *,
                                 group_id: str | None = None) -> dict:
    """Summarize public stems and non-whitelisted materials from earlier papers in the same run/group."""
    whitelist = {normalize_public_text(str(m.get('text') if isinstance(m, dict) else m))
                 for m in (shared_materials or []) if m}
    if group_id:
        prior_items = conn.execute(
            'SELECT item_id, title, variant_label, child_session_id FROM exam_batch_run_items '
            'WHERE run_id=%s AND group_id=%s AND position<%s ORDER BY position',
            (run_id, group_id, current_position),
        ).fetchall()
    else:
        prior_items = conn.execute(
            'SELECT item_id, title, variant_label, child_session_id FROM exam_batch_run_items '
            'WHERE run_id=%s AND position<%s ORDER BY position',
            (run_id, current_position),
        ).fetchall()
    avoid_stems, avoid_materials = [], []
    for _item_id, title, variant, child_sid in prior_items:
        row = conn.execute(
            'SELECT document FROM draft_first_content_revisions WHERE session_id=%s ORDER BY revision DESC LIMIT 1',
            (child_sid,),
        ).fetchone()
        if not row or not isinstance(row[0], dict):
            continue
        doc = row[0]
        for q in extract_public_questions(doc):
            if q['normalized'] and q['normalized'] not in whitelist:
                avoid_stems.append({
                    'source_title': title,
                    'variant_label': variant,
                    'number_label': q['number_label'],
                    'fingerprint': q['fingerprint'],
                    'excerpt': q['text'][:80],
                })
        for node in doc.get('nodes') or []:
            if isinstance(node, dict) and node.get('kind') == 'shared_material':
                norm = normalize_public_text(node.get('text') or '')
                if norm and norm not in whitelist:
                    avoid_materials.append({'source_title': title, 'fingerprint': text_fingerprint(norm),
                                            'excerpt': str(node.get('text') or '')[:80]})
    return {
        'public_only': True,
        'prior_stem_count': len(avoid_stems),
        'avoid_stems': avoid_stems[:250],
        'avoid_materials': avoid_materials[:50],
    }
