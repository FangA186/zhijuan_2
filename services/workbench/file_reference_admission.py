"""Resolve only current-session originals under the admission transaction."""
import copy
import re
from .file_references import reference_selection, set_file_references
from .file_reference_content import selected_text, MAX_FILE_CHARACTERS, MAX_TOTAL_CHARACTERS


def _metadata(asset, template_id, source_revision, session_id, *, mention_name=None):
    if (not isinstance(asset.get('asset_id'), str) or not isinstance(asset.get('filename'), str)
            or not isinstance(asset.get('media_type'), str)
            or not re.fullmatch(r'[0-9a-f]{64}', str(asset.get('sha256', '')))):
        raise ValueError('引用文件缺少可信原件身份')
    result = {'asset_id': asset['asset_id'], 'name': asset['filename'], 'media_type': asset['media_type'],
              'template_id': template_id, 'source_sha256': asset['sha256'],
              'source_revision': source_revision, 'session_id': session_id, 'content_status': 'PENDING_PARSE'}
    if asset.get('source_purpose') in {'template', 'supplementary'}:
        result['source_purpose'] = asset['source_purpose']
    if mention_name and mention_name != asset['filename']:
        result['mention_name'] = mention_name
    return result


def resolve_existing_references(conn, session_id, ids, *, reference_count=None):
    ids, _ = reference_selection(ids)
    resolved = []
    for asset_id in ids:
        row = conn.execute('SELECT kind,file FROM workbench_files '
            'WHERE session_id=%s AND file_id=%s FOR SHARE', (session_id, asset_id)).fetchone()
        if not row or row[0] != 'original' or row[1].get('kind') != 'original' or row[1].get('id') != asset_id:
            raise ValueError('只能引用当前会话已上传的原始文件')
        file = row[1]
        if file.get('status') != 'READY':
            raise ValueError('引用文件尚未就绪')
        source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
            'WHERE template_id=%s FOR SHARE', (file.get('template_id'),)).fetchone()
        bundle = source[1] if source else None
        from .source_reference_groups import preview_assets
        assets = preview_assets(bundle)
        originals = [a for a in assets if a.get('role') == 'original' and a.get('asset_id') == asset_id]
        if not source or len(originals) != 1:
            raise ValueError('引用文件尚未形成可核对的解析来源')
        ref = _metadata(originals[0], file['template_id'], source[0], session_id)
        if ref['name'] != file.get('name') or ref['media_type'] != file.get('media_type'):
            raise ValueError('引用文件注册身份与原件不一致')
        limit = min(MAX_FILE_CHARACTERS, MAX_TOTAL_CHARACTERS // (reference_count or len(ids)))
        content = selected_text(bundle, ref, limit=limit)
        ref.update(content_status=content['content_status'], truncated=content['truncated'])
        resolved.append(ref)
    return resolved


def prepare_upload_references(job, snapshot, indexes, labels):
    result = []
    for index in indexes:
        asset = snapshot['file_refs'][index]
        result.append(_metadata(asset, snapshot['template_id'], job['source_revision'],
                                job['workbench_session_id'], mention_name=labels[index]))
    return result


def resolve_upload_references(conn, job, *, snapshot=None):
    ids = job.get('referenced_file_ids') or []
    pending = copy.deepcopy(job.get('pending_file_references') or [])
    if not ids and not pending:
        return
    if not snapshot:
        raise ValueError('缺少待上传引用的原件快照')
    from .upload_source_purposes import current_upload_reference_indexes
    ids, indexes = reference_selection(ids, current_upload_reference_indexes(job),
                                        upload_count=len(snapshot['file_refs']))
    labels = job.get('reference_upload_labels') or []
    if len(labels) != len(snapshot['file_refs']) or pending != prepare_upload_references(job, snapshot, indexes, labels):
        raise ValueError('待上传引用与实际原件不匹配')
    references = resolve_existing_references(conn, job['workbench_session_id'], ids, reference_count=len(ids) + len(pending)) + pending
    if len(references) > 10 or len({r['asset_id'] for r in references}) != len(references):
        raise ValueError('文件引用不能重复且最多10项')
    if any(r.get('session_id') != job['workbench_session_id'] for r in pending):
        raise ValueError('待上传引用不属于当前会话')
    set_file_references(job, None, references)
    job.pop('pending_file_references', None)
    job.pop('reference_upload_labels', None)


def automatic_supplementary_ids(conn, session_id, state):
    context = state.get('upload_source_context') or {}
    if not context:
        return []
    source = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
        'WHERE template_id=%s FOR SHARE', (context.get('template_id'),)).fetchone()
    if (not source or source[0] != context.get('source_revision') or not source[1]
            or source[1].get('source_purpose_digest') != context.get('source_purpose_digest')):
        raise ValueError('当前补充资料解析用途或版本尚不可核对')
    from .source_reference_groups import reference_groups
    ids = [group['asset_id'] for group in reference_groups(source[1])
           if group.get('source_purpose') == 'supplementary']
    return reference_selection(list(dict.fromkeys(ids)))[0]
