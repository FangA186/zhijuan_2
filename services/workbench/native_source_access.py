"""Read one immutable original or its mechanically admitted, hash-bound Word variant."""
import copy
import hashlib
import re
from .plan_resume_guard import digest

DOCX = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def normalization_identity(normalization):
    manifest = normalization['manifest']
    return {'original_source_sha256': manifest['original_sha256'],
        'normalized_source_sha256': manifest['normalized_sha256'],
        'source_normalization_digest': digest(normalization)}


def normalization_record(normalization):
    if normalization is None:
        return {}
    return {'source_normalization': copy.deepcopy(normalization), **normalization_identity(normalization)}


def read_native_source(bundle, store, normalization=None):
    from .upload_source_purposes import primary_original_assets
    originals = primary_original_assets(bundle)
    word = [a for a in originals if str(a.get('filename', '')).lower().endswith('.docx')]
    if not word:
        if normalization is not None: raise ValueError('NATIVE_NORMALIZATION_WITHOUT_ORIGINAL')
        return None
    if len(word) != 1 or len(originals) != 1:
        raise ValueError('NATIVE_SINGLE_SOURCE_REQUIRED')
    original = word[0]
    data = store.read(original['storage_key'])
    original_sha = hashlib.sha256(data).hexdigest()
    if original_sha != original.get('sha256'):
        raise ValueError('NATIVE_SOURCE_HASH_MISMATCH')
    if normalization is None:
        return data
    if not isinstance(normalization, dict) or set(normalization) != {'manifest', 'artifact'}:
        raise ValueError('NATIVE_NORMALIZATION_FIELDS_INVALID')
    manifest, artifact = normalization['manifest'], normalization['artifact']
    if not isinstance(manifest, dict) or not isinstance(artifact, dict):
        raise ValueError('NATIVE_NORMALIZATION_FIELDS_INVALID')
    report = manifest.get('equivalence') or {}
    if (manifest.get('validator') != 'native-source-normalization.v1'
            or manifest.get('schema_version') != 1 or manifest.get('accepted') is not True
            or manifest.get('visual_status') != 'MECHANICAL_EQUIVALENCE_PASS'
            or manifest.get('publication_approved') is not False
            or report.get('status') != 'PASS' or report.get('accepted') is not True
            or manifest.get('original_sha256') != original_sha
            or not re.fullmatch(r'[0-9a-f]{64}', str(manifest.get('normalized_sha256', '')))):
        raise ValueError('NATIVE_NORMALIZATION_MECHANICAL_PROOF_INVALID')
    key, asset_id = artifact.get('storage_key'), artifact.get('asset_id')
    if (not isinstance(key, str) or not isinstance(asset_id, str)
            or not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', asset_id)
            or artifact.get('media_type') != DOCX
            or key != original['storage_key'].split('/')[0] + '/' + asset_id + '.docx'
            or artifact.get('sha256') != manifest['normalized_sha256']):
        raise ValueError('NATIVE_NORMALIZATION_ARTIFACT_INVALID')
    normalized = store.read(key)
    if hashlib.sha256(normalized).hexdigest() != manifest['normalized_sha256']:
        raise ValueError('NATIVE_NORMALIZATION_ARTIFACT_HASH_MISMATCH')
    return normalized
