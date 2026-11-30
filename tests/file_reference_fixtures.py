"""Synthetic file lineage and transaction doubles; no real files, database or model."""
import copy
from types import SimpleNamespace


def bundle(asset_id='asset-a', name='范围.pdf', sha='a' * 64):
    original = {'asset_id': asset_id, 'filename': name, 'media_type': 'application/pdf', 'sha256': sha, 'role': 'original'}
    return {'complete': True, 'errors': [], 'assets': [original,
        {'asset_id': 'preview-a', 'role': 'document_pdf', 'source_asset_id': asset_id},
        {'asset_id': 'other', 'filename': '未引用.pdf', 'media_type': 'application/pdf', 'sha256': 'b' * 64, 'role': 'original'}],
        'segments': [{'asset_id': 'preview-a', 'source_id': 'selected-1', 'kind': 'text', 'page': 1, 'text': 'SELECTED_CONTENT'},
                     {'asset_id': 'other', 'source_id': 'other-1', 'kind': 'text', 'text': 'UNSELECTED_CONTENT'},
                     {'asset_id': asset_id, 'kind': 'image', 'visual_fallback': True, 'text': 'VISUAL_PLACEHOLDER'},
                     {'asset_id': asset_id, 'kind': 'image', 'text': '原件内嵌图像；文字未转写，保留图像原件，不补造描述。'}]}


def reference():
    return {'asset_id': 'asset-a', 'name': '范围.pdf', 'media_type': 'application/pdf',
            'template_id': 'template-a', 'source_sha256': 'a' * 64, 'source_revision': 'revision-a', 'session_id': 'session-a', 'content_status': 'READY_TEXT', 'truncated': False}


class ReferenceConnection:
    def __init__(self):
        self.file = {'id': 'asset-a', 'name': '范围.pdf', 'kind': 'original', 'status': 'READY',
                     'template_id': 'template-a', 'media_type': 'application/pdf'}
        self.bundle = bundle()
        self.kind, self.revision, self.calls = 'original', 'revision-a', []
        self.session = (4, {})
        self.prior = None
    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        value = None
        if sql.startswith('SELECT kind,file'):
            value = (self.kind, self.file) if params == ('session-a', 'asset-a') else None
        elif sql.startswith('SELECT source_revision,source_bundle'):
            value = (self.revision, self.bundle)
        elif sql.startswith('SELECT version,snapshot'):
            value = self.session
        elif sql.startswith('SELECT request_hash'):
            value = self.prior
        return SimpleNamespace(fetchone=lambda: copy.deepcopy(value), fetchall=lambda: [], rowcount=1)
    def __enter__(self): return self
    def __exit__(self, *_): return False
    def transaction(self):
        from contextlib import nullcontext
        return nullcontext()
