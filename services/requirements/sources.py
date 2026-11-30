"""Collect complete, current requirement sources without reading reference answers."""
from .catalogue import digest

CHUNK_CHARS = 6000
MAX_SOURCE_CHARS = 240000


def chunks(source_id, text, origin):
    if not isinstance(text, str) or not text.strip():
        raise ValueError('要求来源没有可读内容，请补充或移除后重新理解')
    return [{'id': f'{source_id}:{start}', 'origin': origin, 'start': start,
             'text': text[start:start + CHUNK_CHARS], 'source_hash': digest(text)}
            for start in range(0, len(text), CHUNK_CHARS)]


def collect_sources(session, values, *, bundle_loader=None, file_store=None):
    from services.workbench.file_references import without_reference_labels
    from .extract import docx_has_pictures, docx_text
    if bundle_loader is None:
        from services.template_documents.repository import TemplateDocumentRepository
        bundle_loader = TemplateDocumentRepository().get_source_bundle
    if file_store is None:
        from services.template_search.storage import TemplateFileStore
        file_store = TemplateFileStore()
    result = []
    scope = values.get('taught_scope') or {}
    raw = scope.get('topics')
    if not isinstance(raw, list) or any(not isinstance(v, str) for v in raw) or not raw:
        raise ValueError('请填写本次考查范围原文')
    result += chunks('scope', '\n'.join(raw), '教师填写的考查范围')
    revised = session['state'].get('message_text_revisions') or {}
    for message in session.get('messages', []):
        if message.get('role') != 'user' or str(message['id']).startswith(('guidance:', 'requirements:')):
            continue
        text = without_reference_labels(revised.get(message['id'], message.get('text', '')), message.get('file_references'))
        if text.strip(): result += chunks('message:' + message['id'], text, '教师消息')
    overrides = session['state'].get('material_text_overrides') or {}
    for file in session.get('files', []):
        if file.get('kind') != 'original' or file.get('source_purpose') != 'supplementary':
            continue
        bundle = bundle_loader(file.get('template_id')) or {}
        from services.workbench.source_reference_groups import reference_group
        group = reference_group(bundle, file['id'])
        originals = [a for a in group.get('assets', []) if a.get('asset_id') == file['id'] and a.get('role') == 'original']
        if len(originals) != 1 or not group.get('complete') or group.get('errors'):
            raise ValueError('补充材料尚未完整读取，请先核对材料')
        asset = originals[0]
        if asset.get('source_purpose') != 'supplementary':
            raise ValueError('材料用途绑定不一致')
        media = asset.get('media_type', '')
        if media in {'image/png', 'image/jpeg'} and overrides.get(file['id']) is None:
            continue  # carried to the model as vision context, not as a text source
        text = overrides.get(file['id'])
        if text is None and media == 'application/pdf':
            from .pdf_material import checked_bytes, pages
            for page, native_text, _ in pages(checked_bytes(file_store, asset)):
                if native_text:
                    result += chunks(f'file:{file["id"]}:p{page}', native_text, f'{file["name"]} 第 {page} 页')
            continue
        from .mineru_sources import is_mineru_group, extracted_text
        if text is None and is_mineru_group(bundle,group):
            text = extracted_text(group,asset)
        if text is None:
            if media != 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
                raise ValueError('此补充材料需先核对并提供完整文字，不能默默跳过图片要求')
            data = file_store.read(asset['storage_key'])
            text = docx_text(data)
            if docx_has_pictures(data) and not _page_previews(group):
                raise ValueError('补充文档含图片且没有可渲染页面，请先核对完整文字')
        result += chunks('file:' + file['id'], text, file['name'])
    if sum(len(row['text']) for row in result) > MAX_SOURCE_CHARS:
        raise ValueError('本次要求超过完整处理容量，请分开出卷；没有截断或调用模型')
    return result

def _page_previews(group):
    return [a for a in group.get('assets', []) if a.get('role') == 'page_preview']
