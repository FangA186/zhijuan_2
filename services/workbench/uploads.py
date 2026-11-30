"""Admit one durable, single-call structure parse without fabricated context."""
from __future__ import annotations

import hashlib
import json
from uuid import uuid4

from services.template_documents.jobs import ParseJobRepository
from services.template_documents.repository import TemplateDocumentRepository
from services.template_documents.service import TemplateDocumentService
from services.template_documents.parser_selection import create_upload_with_parser
from services.template_search.storage import TemplateFileStore, validate_files

DOCX_MEDIA = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def normalize_docx_packages(prepared):
    """Drop provably redundant external image links, refuse the rest, return the log.

    Only an external image link that sits beside an embedded copy on the same
    element is removed (no content change). External-only images, linked OLE
    objects and fields still stop the upload with a located reason, because the
    isolated converter must never fetch them.
    """
    from services.template_documents.docx_package import describe_blocked, repair_external_links
    from services.template_documents.source_conversion import check_docx_package
    repairs = {}
    for item in prepared:
        if item.get("media_type") != DOCX_MEDIA:
            continue
        repaired, actions, blocked = repair_external_links(item["bytes"])
        if blocked:
            raise ValueError(f"{item['filename']}：{describe_blocked(blocked)}")
        if actions:
            item["bytes"] = repaired
            repairs[item["filename"]] = actions
        try:
            check_docx_package(item["bytes"])
        except ValueError as exc:
            raise ValueError(f"{item['filename']}：{exc}") from exc
    return repairs



def upload_structure(session_id, target_version, files, idempotency_key, text="", *,
                     referenced_file_ids=None, referenced_upload_indexes=None, structure_upload_indexes=None, input_revision=None):
    from .repository import WorkbenchRepository
    session = WorkbenchRepository().get(session_id)
    if session and session['state'].get('draft_first'):
        from services.material_understanding.storage import save_upload
        return save_upload(session_id, target_version, files, idempotency_key, text,
                           referenced_file_ids=referenced_file_ids,
                           referenced_upload_indexes=referenced_upload_indexes,
                           structure_upload_indexes=structure_upload_indexes)
    if not idempotency_key or len(idempotency_key) > 200: raise ValueError("Idempotency-Key 必填且最多200字符")
    from .file_references import reference_selection
    ids, indexes = reference_selection(referenced_file_ids, referenced_upload_indexes, upload_count=len(files))
    # Hash the teacher's original bytes, not the converted copy: legacy .doc conversion is not
    # byte-stable across converter runs, and an idempotent retry must still replay the same job.
    request = {"session_id": session_id, "version": target_version,
        "files": [(filename, hashlib.sha256(data).hexdigest()) for filename, data in files]}
    if text: request["text"] = text
    if input_revision: request['input_revision_id'] = input_revision['id']
    if structure_upload_indexes is not None:
        from .upload_source_purposes import structure_indexes
        request['structure_upload_indexes'] = structure_indexes(structure_upload_indexes, len(files))
    if ids or indexes:
        request.update(referenced_file_ids=ids, referenced_upload_indexes=indexes)
    digest = hashlib.sha256(json.dumps(request, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    prior = ParseJobRepository().find_request_key(idempotency_key)
    if prior:
        if prior.get("request_hash") != digest: raise ValueError("Idempotency-Key 不能用于不同上传内容")
        return prior
    # validate_files converts Word 97-2003 / RTF to DOCX (content sniffing, not the extension),
    # so every accepted upload reaches parsing in one format; failures surface here as 422.
    if structure_upload_indexes is None:
        prepared = validate_files(files)
        primary = None
    else:
        from .upload_source_purposes import validate_purposed_files
        prepared, primary = validate_purposed_files(files, structure_upload_indexes)
    repairs = normalize_docx_packages(prepared)
    template_id, source_revision = str(uuid4()), str(uuid4())
    store = TemplateFileStore()
    try:
        from services.template_documents.input_provenance import save_input_refs
        refs = save_input_refs(store, template_id, files, prepared, repairs)
        if primary is not None:
            from .upload_source_purposes import bind_source_purposes
            refs = bind_source_purposes(refs, primary, source_revision)
        draft = TemplateDocumentService._empty_document(template_id,
            [ref for ref in refs if ref.get('source_purpose') != 'supplementary'])
        snapshot = {"template_id": template_id, "template_version": 1, "structure_version": 1,
            "source_kind": "upload", "target_region": None, "source_region": None,
            "curriculum": None, "purpose": None, "file_refs": refs, "structure": {},
            "complete": False, "confirmation_id": None, "source_revision": source_revision}
        job = ParseJobRepository.new_job(template_id, idempotency_key, digest, 1,
            source_revision=source_revision, output_mode="structure_only", workbench_session_id=session_id,
            workbench_target_version=target_version)
        if primary is not None:
            from .upload_source_purposes import purpose_digest
            snapshot['structure_upload_indexes'] = primary
            snapshot['source_purpose_digest'] = purpose_digest(refs, source_revision)
            job.update(structure_upload_indexes=primary, source_purpose_digest=snapshot['source_purpose_digest'])
            job['automatic_supplementary_indexes'] = [index for index in range(len(refs)) if index not in primary]
        job["workbench_message_id"] = "upload:" + idempotency_key
        job["workbench_text"] = text
        if input_revision:
            job['input_revision_id'] = input_revision['id']
            job['material_text_overrides'] = {refs[i]['asset_id']: item['material_text']
                for i, item in enumerate(input_revision['files']) if item.get('material_text')}
        automatic = job.get('automatic_supplementary_indexes') or []
        if ids or indexes or automatic:
            from .file_reference_admission import prepare_upload_references
            job.update(referenced_file_ids=ids, referenced_upload_indexes=indexes,
                       reference_upload_labels=[filename for filename, _ in files])
            from .upload_source_purposes import current_upload_reference_indexes
            selected = current_upload_reference_indexes(job)
            reference_selection(ids, selected, upload_count=len(files))
            job['pending_file_references'] = prepare_upload_references(job, snapshot, selected, job['reference_upload_labels'])
        stored = create_upload_with_parser(TemplateDocumentRepository(), snapshot, draft, job)
        if stored.get("template_id") != template_id: store.remove_template(template_id)
        return stored
    except Exception:
        store.remove_template(template_id)
        raise
