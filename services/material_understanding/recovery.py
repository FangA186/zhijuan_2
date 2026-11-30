"""Deterministic fault isolation and normalization for material understanding."""
from __future__ import annotations

import time
from pathlib import Path

_TOP_KEYS = ('schema_version', 'status', 'values', 'field_issues', 'source_status', 'multi_paper_suggestion')
_VALUE_KEYS = (
    'title', 'region', 'duration_minutes', 'purpose', 'difficulty_level',
    'difficulty_distribution', 'reference_question_policy', 'content_requirements',
    'target_total_score_x100', 'paper_delivery',
)
_SUPPORTED_SUFFIXES = {'.docx', '.pdf', '.png', '.jpg', '.jpeg'}


def normalize_understanding_payload(payload):
    """Fill missing nullable schema slots without inventing non-null semantic facts."""
    if not isinstance(payload, dict):
        return payload
    normalized = {key: payload[key] for key in _TOP_KEYS if key in payload}
    normalized.setdefault('schema_version', 1)
    normalized.setdefault('field_issues', [])
    normalized.setdefault('source_status', [])
    raw_values = normalized.get('values')
    if isinstance(raw_values, dict):
        normalized['values'] = {key: raw_values.get(key) for key in _VALUE_KEYS}
    return normalized


def is_partial_usable(payload) -> bool:
    """True when NEEDS_FALLBACK still has at least one readable source."""
    if not isinstance(payload, dict) or payload.get('status') != 'NEEDS_FALLBACK':
        return False
    rows = payload.get('source_status') or []
    return any(isinstance(row, dict) and row.get('status') == 'read' for row in rows)


def isolated_parser_assist(context, paths, read_document_fn=None):
    """Parse each attachment independently; isolate unreadable files."""
    if read_document_fn is None:
        from services.template_documents.mineru.runner import read_document
        read_document_fn = read_document
    result = []
    deadline = time.monotonic() + 240
    for raw_path in paths:
        source = Path(raw_path)
        suffix = source.suffix.lower()
        if suffix not in _SUPPORTED_SUFFIXES:
            result.append({'filename': source.name, 'status': 'unreadable',
                           'error': 'MATERIAL_FALLBACK_FORMAT_UNSUPPORTED'})
            continue
        try:
            with read_document_fn(source.read_bytes(), suffix, deadline) as (data, _export):
                result.append({'filename': source.name, 'parsed': data})
        except Exception as exc:
            result.append({'filename': source.name, 'status': 'unreadable',
                           'error': type(exc).__name__})
    has_readable_file = any('parsed' in item for item in result)
    has_non_file = any(s.get('kind') != 'file' for s in (context.get('sources') or []))
    if paths and not has_readable_file and not has_non_file:
        raise ValueError('MATERIAL_FALLBACK_FORMAT_UNSUPPORTED')
    return {
        **context,
        'parser_assistance': result,
        'instruction': (
            'Compare assistance to original files. Mark unreadable files as '
            'unreadable in source_status instead of failing readable sources.'
        ),
    }
