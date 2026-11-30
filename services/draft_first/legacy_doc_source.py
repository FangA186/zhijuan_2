"""Cached LibreOffice conversion helpers for legacy .doc/.rtf template sources."""
from hashlib import sha256
import logging
import os
from pathlib import Path

from services.template_documents.source_conversion import legacy_to_docx

_logger = logging.getLogger(__name__)
DOCX_MEDIA = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
LEGACY_DOC_MEDIA = frozenset({'application/msword', 'application/rtf', 'text/rtf'})


def is_legacy_word(media_type='', filename=''):
    low_media = str(media_type or '').strip().lower()
    low_name = str(filename or '').strip().lower()
    return low_media in LEGACY_DOC_MEDIA or low_name.endswith(('.doc', '.rtf'))


def _extension(media_type='', filename=''):
    low_name = str(filename or '').strip().lower()
    if low_name.endswith('.rtf') or str(media_type or '').strip().lower() in {'application/rtf', 'text/rtf'}:
        return '.rtf'
    return '.doc'


def _converter_label():
    try:
        from services.template_documents.input_provenance import converter_version
        return converter_version()
    except Exception:
        return 'libreoffice'


def _cache_dir():
    configured = (os.environ.get('ZHIJUAN_DOC_CACHE_DIR') or '').strip()
    if configured:
        return Path(configured)
    return Path(__file__).resolve().parents[2] / '.runtime' / 'doc-cache'


def convert_legacy_doc_bytes(raw, *, filename='', media_type=''):
    """Convert .doc/.rtf bytes to .docx with sha256-keyed local cache."""
    from .legacy_doc_anchors import normalize_legacy_doc_anchors
    digest = sha256(raw).hexdigest()
    ext = _extension(media_type, filename)
    cache_dir = _cache_dir()
    cache_path = cache_dir / f'{digest}.v2.docx'
    if cache_path.is_file():
        cached = cache_path.read_bytes()
        if cached[:2] == b'PK':
            return cached, _converter_label()
    converted = normalize_legacy_doc_anchors(legacy_to_docx(raw, extension=ext))
    try:
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = cache_dir / f'{digest}.{os.getpid()}.tmp'
        tmp.write_bytes(converted)
        os.replace(tmp, cache_path)
    except OSError:
        pass
    return converted, _converter_label()


def convert_uploaded_template_doc(store, template_id, ref, raw):
    """Best-effort upload-time .doc/.rtf -> .docx asset stored alongside the original."""
    if ref.get('source_purpose') != 'template' or not is_legacy_word(ref.get('media_type'), ref.get('filename')):
        return None
    try:
        converted, version = convert_legacy_doc_bytes(
            raw, filename=ref.get('filename', ''), media_type=ref.get('media_type', ''),
        )
    except Exception as exc:
        _logger.warning('Legacy template conversion skipped for %s (%s)', ref.get('asset_id'), type(exc).__name__)
        return None
    stem = Path(ref.get('filename') or 'template.doc').stem or 'template'
    saved = store.save(template_id, f'{stem}.docx', converted)
    return {
        **saved,
        'role': 'original',
        'media_type': DOCX_MEDIA,
        'source_purpose': 'template',
        'converted_from': ref.get('media_type') or 'application/msword',
        'original_sha256': ref.get('sha256'),
        'original_input_ref': {k: ref.get(k) for k in ('asset_id', 'sha256', 'media_type', 'filename', 'storage_key')},
        'converter_version': version,
    }


def read_legacy_reference_docx(bundle, template_id, revision, store):
    """Fallback conversion for already-uploaded legacy .doc/.rtf templates."""
    legacy = [a for a in bundle.get('assets', []) if a.get('role') == 'original' and a.get('storage_key')
              and is_legacy_word(a.get('media_type'), a.get('filename'))]
    legacy.sort(key=lambda a: 0 if a.get('source_purpose') == 'template' else 1)
    for asset in legacy:
        try:
            raw = store.read(asset['storage_key'])
            raw_hash = sha256(raw).hexdigest()
            if asset.get('sha256') and asset['sha256'] != raw_hash:
                return None, {'read_status': 'READ_FAILED'}
            data, version = convert_legacy_doc_bytes(
                raw, filename=asset.get('filename', ''), media_type=asset.get('media_type', ''),
            )
        except Exception:
            return None, {'read_status': 'READ_FAILED'}
        refs = {
            'template_id': template_id, 'source_revision': revision,
            'original_sha256': asset.get('sha256') or raw_hash,
            'original_asset_id': asset.get('asset_id'), 'converted_asset_id': asset.get('asset_id'),
            'converted_sha256': sha256(data).hexdigest(),
            'original_media_type': asset.get('media_type') or 'application/msword',
            'converter_version': version,
        }
        return data, refs
    return None, None
