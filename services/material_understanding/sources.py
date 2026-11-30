"""Collect only the current teacher-selected material identities and original files."""
from copy import deepcopy
from pathlib import Path

from services.requirements.catalogue import digest
from services.template_search.storage import TemplateFileStore


def _ignored_ids(session):
    raw = (session['state'].get('material_understanding') or {}).get('ignored_file_ids') or []
    return sorted({str(item) for item in raw if item})


def _source_identity(session):
    state = session['state']
    base = [state.get('curriculum_selection'), state.get('material_reference_id'),
            [(f['id'], f.get('status'), f.get('source_purpose')) for f in session.get('files', []) if f.get('kind') == 'original'],
            [(m['id'], m.get('text'), m.get('attachments')) for m in session.get('messages', []) if m.get('role') == 'user']]
    ignored = _ignored_ids(session)
    if ignored:
        base.append(('ignored', ignored))
    return base


def epoch(session):
    return digest(_source_identity(session))


def matches_epoch(session, expected):
    facts = _source_identity(session)
    # Earlier runs also hashed an answer-card template they never read.
    return (expected == digest(facts) or expected == digest([*facts, None])
            or expected == digest([*facts, session['state'].get('answer_sheet_template')]))


def collect(session, *, store=None, templates=None):
    from services.template_documents.repository import TemplateDocumentRepository
    store = store or TemplateFileStore()
    templates = templates or TemplateDocumentRepository()
    state, sources, paths = session['state'], [], []
    selection = state.get('curriculum_selection')
    if selection:
        sources.append({'source_id': 'curriculum', 'kind': 'curriculum_selection',
                        'content': deepcopy(selection), 'coverage': 'selected_metadata_and_scope'})
    current = state.get('material_reference_id') or (state.get('structure') or state.get('mineru_outline') or {}).get('template_id')
    cache = {}
    ignored = set(_ignored_ids(session))
    for item in session.get('files', []):
        if item.get('kind') != 'original' or item.get('status') != 'READY':
            continue
        if item.get('id') in ignored:
            continue
        if item.get('source_purpose') != 'supplementary' and current and item.get('template_id') != current:
            continue
        tid = item.get('template_id')
        ref = item.get('original_ref')
        if not ref:
            if tid not in cache:
                bundle = templates.get_source_bundle(tid) or {}
                snapshot = templates.get_source_snapshot(tid) or {}
                groups = (bundle.get('supplementary') or {}).get('groups', [])
                cache[tid] = bundle.get('assets', []) + snapshot.get('file_refs', []) + [a for g in groups for a in g.get('assets', [])]
            ref = next((r for r in cache[tid] if r.get('asset_id') == item['id']), None)
        if not ref:
            raise ValueError('MATERIAL_ORIGINAL_MISSING')
        raw = store.read(ref['storage_key'])
        import hashlib
        if hashlib.sha256(raw).hexdigest() != ref['sha256']:
            raise ValueError('MATERIAL_ORIGINAL_CHANGED')
        path = str((store.root / ref['storage_key']).resolve())
        paths.append(path)
        sources.append({'source_id': item['id'], 'kind': 'file', 'name': item['name'],
                        'purpose': item.get('source_purpose') or 'template',
                        'sha256': ref['sha256'], 'workspace_path': 'materials/' + Path(path).name})
    for message in session.get('messages', []):
        if message.get('role') == 'user' and message.get('text', '').strip():
            sources.append({'source_id': 'message:' + message['id'], 'kind': 'text',
                            'content': message['text'], 'created_at': message.get('created_at')})
    if not sources:
        raise ValueError('MATERIAL_INPUT_EMPTY')
    return {'sources': sources, 'input_epoch': epoch(session)}, tuple(paths), epoch(session)


def projection(session):
    value = deepcopy(session['state'].get('material_understanding'))
    if value is not None:
        value.setdefault('ignored_file_ids', [])
        value['stale'] = not matches_epoch(session, value.get('input_epoch'))
        value.pop('input_epoch', None)
        fields = value.setdefault('values', {})
        ready_like = value.get('status') in {'COMPLETED', 'PARTIAL', 'MANUAL_OVERRIDE'}
        if ready_like and not value['stale']:
            from .title import prefill_title
            title = prefill_title(fields, session)
            if title:
                fields['title'] = title
                value['field_issues'] = [issue for issue in value.get('field_issues', []) if issue['key'] != 'title']
        if (ready_like and not value['stale']
                and 'difficulty_distribution' not in fields and not fields.get('difficulty_level')):
            from .difficulty import explicit_legacy_distribution
            ratio = explicit_legacy_distribution(session.get('messages', []), fields.get('content_requirements'))
            if ratio:
                fields.update(difficulty_level='custom', difficulty_distribution=ratio)
                value['field_issues'] = [i for i in value.get('field_issues', []) if i['key'] != 'difficulty_level']
    return value
