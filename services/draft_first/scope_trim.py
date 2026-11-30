"""Versioned local content revision that drops explicitly chosen section lead-in lines.

No model call and no keyword guessing: the caller names the exact section node and the
exact paragraph texts to remove, so a one-off scope correction stays auditable and never
becomes a download-time filter for other papers.
"""
from __future__ import annotations

import copy
import json

from .repository_base import WorkbenchConflict
from .validation import validate_paper


class ScopeTrimError(ValueError):
    """The requested section text change does not match the current draft."""


def _section(document, node_id):
    node = next((item for item in document['nodes'] if item['node_id'] == node_id), None)
    if node is None or node['kind'] != 'section' or node.get('parent_id') is not None:
        raise ScopeTrimError('只能修订顶层章节文字：' + node_id)
    return node


def _validate_lines(node, drops):
    """Match each drop against exactly one non-title line of the section text."""
    lines = (node.get('text') or '').split('\n')
    keep, removed = [], []
    for line in lines:
        matched = [text for text in drops if text.strip() == line.strip()]
        if matched:
            removed.append(line)
            continue
        keep.append(line)
    if len(removed) != len(drops):
        raise ScopeTrimError('所要删除的章节文字不在当前内容中：' + node['node_id'])
    while keep and not keep[0].strip():
        keep.pop(0)
    if not keep or not keep[0].strip():
        raise ScopeTrimError('章节标题不能为空：' + node['node_id'])
    if any(not line.strip() for line in keep[1:]):
        keep = [line for line in keep if line.strip()]
    return '\n'.join(keep), removed


def trim_document(document, drops):
    """Pure section-text trim used by the versioned revision writer and by tests."""
    trimmed = copy.deepcopy(document)
    removed = {}
    for node_id, drops_for_node in drops.items():
        node = _section(trimmed, node_id)
        text, dropped = _validate_lines(node, list(drops_for_node))
        node['text'] = text
        removed[node_id] = dropped
    return trimmed, removed


def trim_section_leadin(repository, session_id, *, expected_version, base_revision, drops, reason):
    """Create one content revision with the named section paragraphs removed.

    ``drops`` maps a root section node id to the exact leading paragraphs to drop. The
    revision keeps the rest of the paper, keeps the previous revision, and is recorded as
    ``scope_trim:<reason>`` so the change is visible next to the original generation.
    """
    if not reason or not str(reason).strip():
        raise ScopeTrimError('必须记录本次局部修订原因')
    if not isinstance(drops, dict) or not drops:
        raise ScopeTrimError('必须指明要删除的章节文字')
    marker = 'scope_trim:' + str(reason).strip()
    repo = repository
    with repo.psycopg.connect(repo.dsn) as conn, conn.transaction():
        repo._lock(conn, session_id)
        exam_id, version, state = repo._session(conn, session_id, lock=True)
        if version != expected_version:
            raise WorkbenchConflict('工作会话版本已变化，请刷新后重试')
        repo._assert_idle(conn, state)
        spec, content_revision, scoring_revision = repo._draft(conn, session_id, lock=True)
        if content_revision != base_revision:
            raise WorkbenchConflict('初稿已更新，请刷新后重试')
        existing = conn.execute(
            "SELECT revision FROM draft_first_content_revisions WHERE session_id=%s AND created_by=%s "
            "ORDER BY revision DESC LIMIT 1", (session_id, marker)).fetchone()
        if existing:
            return {'revision': existing[0], 'already_trimmed': True, 'removed': {}}
        document = repo._content(conn, session_id, content_revision)
        if document.get('revision') != content_revision:
            raise ScopeTrimError('读取的初稿版本与当前版本不一致')
        trimmed, removed = trim_document(document, drops)
        trimmed['revision'] = content_revision + 1
        updated = validate_paper(trimmed)
        digest = repo.hash(updated)
        conn.execute('INSERT INTO draft_first_content_revisions(session_id,revision,base_revision,'
                     'document,content_hash,created_by) VALUES (%s,%s,%s,%s::jsonb,%s,%s)',
                     (session_id, updated['revision'], content_revision,
                      json.dumps(updated, ensure_ascii=False), digest, marker))
        conn.execute('UPDATE draft_first_sessions SET content_revision=%s,updated_at=now() WHERE session_id=%s',
                     (updated['revision'], session_id))
        repo._invalidate(conn, session_id)
        from .layout_rebind import rebind_after_content
        rebind_after_content(conn, session_id, updated)
        repo._publish_revision(conn, session_id, state, updated['revision'], scoring_revision, None)
        return {'revision': updated['revision'], 'content_hash': digest,
                'status': updated['status'], 'exam_id': exam_id,
                'already_trimmed': False, 'removed': removed}


def read_section_lines(repository, session_id, revision):
    """Return every root section and its current text lines for an explicit selection."""
    repo = repository
    with repo.psycopg.connect(repo.dsn) as conn:
        conn.execute('SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY')
        document = repo._content(conn, session_id, revision)
    result = []
    for node in document['nodes']:
        if node['kind'] != 'section' or node.get('parent_id') is not None:
            continue
        result.append({'node_id': node['node_id'],
                       'lines': (node.get('text') or '').split('\n')})
    return result
