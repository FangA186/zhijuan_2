"""Prepare primary physical source only for structure; auxiliary OCR remains private context."""
import copy
from services.template_search.storage import validate_files
from services.template_documents.source_bundle import prepare_source_bundle
from .upload_source_purposes import validate_purpose_snapshot, structure_file_refs


def _prepared(refs, store):
    files = [(ref['filename'], store.read(ref['storage_key'])) for ref in refs]
    prepared = validate_files(files)
    for item, ref in zip(prepared, refs, strict=True):
        item['original_ref'] = ref
    return prepared


def prepare_mixed_source_bundle(snapshot, job, store):
    validate_purpose_snapshot(snapshot, job)
    prepare = prepare_source_bundle
    if job.get('file_parser','legacy') != 'legacy':
        from services.template_documents.parser_selection import bundle_parser
        prepare = bundle_parser(job['file_parser'])
    primary = structure_file_refs(snapshot)
    bundle = prepare(_prepared(primary, store), job['template_id'], store)
    bundle['source_purpose_digest'] = job['source_purpose_digest']
    groups = []
    for ref in snapshot['file_refs']:
        if ref['source_purpose'] != 'supplementary':
            continue
        extracted = prepare(_prepared([ref], store), job['template_id'], store, include_reference_layout=False)
        segments = [{**segment, 'source_id': f"supp-{ref['asset_id']}-{segment['source_id']}",
                     'context_only': True, 'supplementary': True} for segment in extracted.get('segments', [])]
        groups.append({'file_parser': job.get('file_parser','legacy'), 'source_purpose': 'supplementary', 'asset_id': ref['asset_id'], 'source_sha256': ref['sha256'],
            'assets': copy.deepcopy(extracted.get('assets', [])), 'segments': segments,
            'preview_pages': copy.deepcopy(extracted.get('pages', [])), 'complete': extracted.get('complete') is True,
            'errors': copy.deepcopy(extracted.get('errors', []))})
    bundle['supplementary'] = {'schema_version': 1, 'groups': groups}
    return bundle
