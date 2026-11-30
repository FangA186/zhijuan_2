"""Persist and read pure-layout Word overrides without bumping content_revision."""
import copy
from hashlib import sha256

from services.template_search.storage import TemplateFileStore
from services.workbench.repository import WorkbenchConflict
from .repository_base import now

STATE_KEY = 'draft_first_layout_override'


def public_layout_override(state, content_revision, scoring_revision):
    """Return safe public metadata when an active layout override matches current revisions."""
    item = (state or {}).get(STATE_KEY)
    if not isinstance(item, dict):
        return None
    if item.get('content_revision') != content_revision:
        return None
    if int(item.get('scoring_revision') or 0) != int(scoring_revision or 0):
        return None
    return {
        'layout_revision': int(item.get('layout_revision') or 1),
        'content_revision': item['content_revision'],
        'scoring_revision': int(item.get('scoring_revision') or 0),
        'summary': item.get('summary') or '',
        'updated_at': item.get('updated_at') or '',
        'sha256': item.get('sha256') or '',
    }


def read_layout_override(state, content_revision, scoring_revision, store=None):
    """Return verified .docx bytes for an active matching layout override, else None."""
    item = (state or {}).get(STATE_KEY)
    if not isinstance(item, dict):
        return None
    if item.get('content_revision') != content_revision:
        return None
    if int(item.get('scoring_revision') or 0) != int(scoring_revision or 0):
        return None
    key = item.get('storage_key')
    expected = item.get('sha256')
    if not key or not expected:
        return None
    file_store = store or TemplateFileStore()
    try:
        raw = file_store.read(key)
    except Exception:
        return None
    if sha256(raw).hexdigest() != expected:
        return None
    return raw


def save_layout_override(repo, sid, target_version, content_revision, scoring_revision,
                         docx_bytes, summary, *, key=None, store=None):
    """Save a validated .docx layout override with optimistic concurrency & idempotency."""
    file_store = store or TemplateFileStore()
    digest = sha256(docx_bytes).hexdigest()
    req_hash = repo.hash({
        'op': 'save_layout_override', 'sid': sid,
        'content_revision': content_revision, 'scoring_revision': int(scoring_revision or 0),
        'sha256': digest, 'summary': summary,
    })
    asset = file_store.save('draft-layout-override-' + sid, f'layout-r{content_revision}.docx', docx_bytes)
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        repo._lock(conn, sid)
        if key:
            prior = repo._prior(conn, sid, key, req_hash)
            if prior is not None:
                return prior.get('layout_override')
        _, version, state = repo._session(conn, sid, lock=True)
        if target_version is not None and version != target_version:
            raise WorkbenchConflict('会话已更新，请刷新后重试。')
        _, cur_rev, cur_score = repo._draft(conn, sid)
        if cur_rev != content_revision:
            raise WorkbenchConflict('初稿内容已更新，请刷新后重试。')
        next_state = copy.deepcopy(state)
        prev = next_state.get(STATE_KEY) or {}
        next_layout_rev = int(prev.get('layout_revision') or 0) + 1
        record = {
            'storage_key': asset['storage_key'],
            'sha256': digest,
            'byte_length': len(docx_bytes),
            'content_revision': content_revision,
            'scoring_revision': int(cur_score or scoring_revision or 0),
            'layout_revision': next_layout_rev,
            'summary': str(summary or '').strip()[:300] or '已完成版式优化',
            'updated_at': now(),
        }
        next_state[STATE_KEY] = record
        repo._save_state(conn, sid, next_state)
        public = public_layout_override(next_state, content_revision, record['scoring_revision'])
        if key:
            repo._command(conn, key, sid, version, req_hash, {'layout_override': public})
        return public


def reset_layout_override(repo, sid, target_version, *, key=None):
    """Clear the active layout override, reverting preview/download to default rendering."""
    req_hash = repo.hash({'op': 'reset_layout_override', 'sid': sid})
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        repo._lock(conn, sid)
        if key:
            prior = repo._prior(conn, sid, key, req_hash)
            if prior is not None:
                return {'reset': True}
        _, version, state = repo._session(conn, sid, lock=True)
        if target_version is not None and version != target_version:
            raise WorkbenchConflict('会话已更新，请刷新后重试。')
        next_state = copy.deepcopy(state)
        next_state.pop(STATE_KEY, None)
        repo._save_state(conn, sid, next_state)
        if key:
            repo._command(conn, key, sid, version, req_hash, {'reset': True})
        return {'reset': True}
