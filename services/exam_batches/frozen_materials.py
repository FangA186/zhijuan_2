"""Immutable object references for templates, answer sheets and attachments."""
from copy import deepcopy
from hashlib import sha256
from services.requirements.catalogue import digest

_DOCX_MIME = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def read_frozen_reference_docx(structure: dict, *, store=None):
    """Read frozen DOCX bytes strictly by pinned storage_key and sha256."""
    ref = (structure or {}).get('frozen_docx_ref') or {}
    key = ref.get('storage_key')
    if not key:
        return None, {'read_status': 'UNKNOWN'}
    try:
        from services.template_search.storage import TemplateFileStore
        data = (store or TemplateFileStore()).read(key)
    except Exception:
        return None, {'read_status': 'READ_FAILED'}
    actual = sha256(data).hexdigest()
    expected = ref.get('converted_sha256') or ref.get('sha256')
    if expected and actual != expected:
        return None, {'read_status': 'READ_FAILED'}
    refs = {
        'template_id': ref.get('template_id') or structure.get('template_id'),
        'source_revision': ref.get('source_revision'),
        'original_sha256': ref.get('original_sha256') or expected or actual,
        'original_asset_id': ref.get('original_asset_id'),
        'converted_asset_id': ref.get('converted_asset_id'),
        'converted_sha256': actual,
        'original_media_type': ref.get('original_media_type') or _DOCX_MIME,
        'converter_version': ref.get('converter_version'),
        'frozen_storage_key': key,
    }
    return data, refs


def capture_frozen_material_refs(conn, session: dict) -> dict:
    """Capture immutable object references for template, answer card and attachments."""
    state = session.get('state') or {}
    tid = state.get('material_reference_id') or (state.get('structure') or {}).get('template_id')
    docx_ref = None
    if tid:
        row = conn.execute(
            'SELECT source_revision, source_bundle FROM exam_template_document_sources WHERE template_id=%s',
            (tid,),
        ).fetchone()
        if row and isinstance(row[1], dict):
            revision, bundle = row[0], row[1]
            for asset in bundle.get('assets') or []:
                if asset.get('role') == 'original' and asset.get('media_type') == _DOCX_MIME and asset.get('storage_key'):
                    origin = asset.get('original_input_ref') or {}
                    docx_ref = {
                        'template_id': tid, 'source_revision': revision,
                        'storage_key': asset['storage_key'], 'sha256': asset.get('sha256'),
                        'converted_sha256': asset.get('sha256'),
                        'original_sha256': origin.get('sha256') or asset.get('original_sha256'),
                        'original_asset_id': origin.get('asset_id'), 'converted_asset_id': asset.get('asset_id'),
                        'original_media_type': origin.get('media_type') or asset.get('converted_from') or _DOCX_MIME,
                        'converter_version': asset.get('converter_version'),
                    }
                    break
    attachments = [
        {
            'file_id': item.get('id'), 'name': item.get('name'), 'media_type': item.get('media_type'),
            'source_purpose': item.get('source_purpose') or 'template', 'template_id': item.get('template_id'),
            'original_ref': deepcopy(item.get('original_ref')),
        }
        for item in session.get('files') or []
        if item.get('kind') == 'original' and item.get('status') == 'READY'
    ]
    return {
        'template_id': tid,
        'frozen_docx_ref': docx_ref,
        'answer_sheet_template': deepcopy(state.get('answer_sheet_template')),
        'attachments': attachments,
        'snapshot_digest': digest([tid, docx_ref, state.get('answer_sheet_template'), attachments]),
    }
