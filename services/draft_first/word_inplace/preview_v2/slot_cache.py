"""Persistent template-fingerprint cache for AI-recognized non-standard slot mappings."""
from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from services.draft_first.template_source_safety import normalize_source_docx
from services.template_search.storage import TemplateFileStore
from .ai_slot_fallback import map_nonstandard_layout, summarize_body_blocks, validate_slot_mapping

_HEX64 = re.compile(r'^[0-9a-f]{64}$')


def blocks_fingerprint(children) -> str:
    """Stable SHA-256 fingerprint tied directly to body-element summaries and indices."""
    raw = json.dumps(summarize_body_blocks(children), sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode('utf-8')).hexdigest()


def _cache_dir(root: Path | str | None = None) -> Path:
    base = Path(root).resolve() if root is not None else TemplateFileStore().root
    return base / '_slot_mappings'


def _cache_path(fingerprint: str, root: Path | str | None = None) -> Path:
    if not _HEX64.match(fingerprint):
        raise ValueError('Invalid template fingerprint')
    directory = _cache_dir(root)
    return directory / f'{fingerprint}.json'


def load_slot_mapping(children, *, root: Path | str | None = None) -> dict | None:
    """Return validated cached slot mapping for exact template block layout, or None."""
    if not children:
        return None
    fp = blocks_fingerprint(children)
    path = _cache_path(fp, root=root)
    if path.is_symlink() or not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding='utf-8'))
        return validate_slot_mapping(payload, len(children))
    except Exception:
        return None


def save_slot_mapping(children, mapping: dict, *, root: Path | str | None = None) -> str:
    """Atomically store a validated slot mapping keyed by body-block fingerprint."""
    cleaned = validate_slot_mapping(mapping, len(children))
    fp = blocks_fingerprint(children)
    directory = _cache_dir(root)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = _cache_path(fp, root=root)
    if path.is_symlink():
        raise ValueError('Refusing to overwrite symlink in slot cache')
    data = json.dumps(cleaned, ensure_ascii=False, sort_keys=True).encode('utf-8')
    fd, tmp = tempfile.mkstemp(prefix='.slotmap-', dir=directory)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, 'wb') as target:
            target.write(data)
        os.replace(tmp, path)
    except Exception:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
    return fp


def recognize_and_cache_slots(source: bytes, content: dict, *,
                              slot_mapper=None, root: Path | str | None = None) -> dict:
    """Run AI slot mapping once on a non-standard template and persist it by fingerprint."""
    clean = normalize_source_docx(source)
    body = Document(BytesIO(clean)).element.body
    children = [child for child in body if child.tag != qn('w:sectPr')]
    cached = load_slot_mapping(children, root=root) if slot_mapper is None else None
    if cached is not None:
        return {**cached, 'fingerprint': blocks_fingerprint(children), 'cached': True}
    first, frame_pos, q_starts, h_starts = map_nonstandard_layout(
        children, content, slot_mapper=slot_mapper,
    )
    mapping = {
        'header_end_index': first,
        'frame_start_index': frame_pos,
        'question_start_indices': [children.index(el) for el in q_starts],
        'heading_indices': [children.index(el) for el in h_starts],
    }
    fp = save_slot_mapping(children, mapping, root=root)
    return {**mapping, 'fingerprint': fp, 'cached': False}
