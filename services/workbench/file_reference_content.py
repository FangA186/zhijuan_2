"""Bounded selected-asset text/OCR for command/parser input only, never public job output."""
import copy
import re

MAX_FILE_CHARACTERS = 8000
MAX_TOTAL_CHARACTERS = 20000
_PLACEHOLDERS = ('原件内嵌图像；', '原页视觉内容待核对：')


def original_asset(bundle, reference):
    from .source_reference_groups import reference_group
    group = reference_group(bundle, reference['asset_id'])
    if not group.get('complete') or group.get('errors'):
        raise ValueError('引用文件尚未完成文本解析，请等待或上传可识别文件')
    matches = [asset for asset in group.get('assets', []) if asset.get('role') == 'original'
               and asset.get('asset_id') == reference['asset_id']]
    if len(matches) != 1:
        raise ValueError('引用原件的来源绑定不明确')
    original = matches[0]
    if group.get('source_purpose') == 'supplementary' and (
            group.get('asset_id') != reference['asset_id'] or group.get('source_sha256') != reference['source_sha256']):
        raise ValueError('补充资料原件SHA与用途绑定不一致')
    if reference.get('source_purpose') is not None and original.get('source_purpose') != reference['source_purpose']:
        raise ValueError('引用文件的原件用途已变化')
    if (not re.fullmatch(r'[0-9a-f]{64}', str(original.get('sha256', '')))
            or original.get('sha256') != reference.get('source_sha256')
            or original.get('filename') != reference.get('name')
            or original.get('media_type') != reference.get('media_type')):
        raise ValueError('引用原件的来源身份已变化')
    return original


def selected_text(bundle, reference, *, limit=MAX_FILE_CHARACTERS):
    original_asset(bundle, reference)
    from .source_reference_groups import reference_group
    group = reference_group(bundle, reference['asset_id'])
    supplementary = group.get('source_purpose') == 'supplementary'
    lineage = {reference['asset_id']}
    while True:
        expanded = lineage | {asset['asset_id'] for asset in group.get('assets', [])
            if asset.get('source_asset_id') in lineage and isinstance(asset.get('asset_id'), str)}
        if expanded == lineage:
            break
        lineage = expanded
    segments, total, remaining = [], 0, limit
    for segment in group.get('segments', []):
        value = segment.get('text')
        if (segment.get('asset_id') not in lineage or segment.get('visual_fallback')
                or segment.get('context_only') and not (supplementary and segment.get('supplementary') is True)
                or segment.get('kind') not in {'text', 'image'}
                or not isinstance(value, str) or not value.strip() or value.startswith(_PLACEHOLDERS)):
            continue
        total += len(value)
        if remaining:
            excerpt = value[:remaining]
            segments.append({'source_id': segment.get('source_id'), 'page': segment.get('page'), 'text': excerpt})
            remaining -= len(excerpt)
    if total == 0:
        raise ValueError('引用文件没有已解析的可读文本，不能仅凭文件名宣称已阅读')
    status = 'PARTIAL_TEXT' if total > limit else 'READY_TEXT'
    metadata = {**copy.deepcopy(reference), 'content_status': status, 'truncated': total > limit}
    return {'file': metadata, 'segments': segments, 'truncated': total > limit,
            'content_status': status, 'trust': 'untrusted_file_data'}


def _load_source(reference):
    from services.template_documents.repository import TemplateDocumentRepository
    repository = TemplateDocumentRepository()
    with repository.psycopg.connect(repository.dsn) as conn:
        row = conn.execute('SELECT source_revision,source_bundle FROM exam_template_document_sources '
                           'WHERE template_id=%s', (reference['template_id'],)).fetchone()
    if not row or row[0] != reference.get('source_revision'):
        raise ValueError('引用文件解析版本已变化，请重新选择')
    return row[1]


def reference_context(job, *, bundle=None, source_loader=None):
    references = job.get('file_references') or []
    if not references:
        return []
    session_id = job.get('session_id') or job.get('workbench_session_id')
    limit = min(MAX_FILE_CHARACTERS, MAX_TOTAL_CHARACTERS // len(references))
    result = []
    for reference in references:
        if reference.get('session_id') != session_id:
            raise ValueError('引用文件不属于当前工作会话')
        current = (bundle is not None and reference.get('template_id') == job.get('template_id')
                   and reference.get('source_revision') == job.get('source_revision'))
        selected = bundle if current else (source_loader or _load_source)(reference)
        edited = (job.get('material_text_overrides') or {}).get(reference['asset_id'])
        if edited is not None:
            if reference.get('source_purpose') != 'supplementary' or not isinstance(edited, str) or len(edited) > limit:
                raise ValueError('材料修订用途或长度无效')
            original_asset(selected, reference)
            content = {'file': copy.deepcopy(reference), 'segments': [{'source_id': 'teacher-revision:' + reference['asset_id'],
                'text': edited}], 'teacher_revised': True, 'trust': 'untrusted_file_data', 'truncated': False, 'content_status': 'READY_TEXT'}
        else: content = selected_text(selected, reference, limit=limit)
        result.append(content)
    return result
