"""Private physical-page evidence for reference PDF and complex Word inputs."""
import base64
import hashlib
from services.api.settings import settings
from services.template_search.storage import TemplateFileStore


def page_inputs(bundle, *, store=None):
    from .upload_source_purposes import primary_original_assets
    from services.requirements.extract import docx_has_pictures
    from services.template_documents.source_review import has_complex_docx_layout

    store = store or TemplateFileStore()
    originals = primary_original_assets(bundle)
    assets = {a['asset_id']: a for a in bundle.get('assets', [])}
    selected = set()
    for asset in originals:
        media = asset.get('media_type', '')
        if media == 'application/pdf' or media.startswith('image/'):
            selected.add(asset['asset_id'])
        elif media.endswith('wordprocessingml.document'):
            data = store.read(asset['storage_key'])
            if hashlib.sha256(data).hexdigest() != asset['sha256']:
                raise ValueError('参考 Word 原件已变化，请重新上传')
            if docx_has_pictures(data) or has_complex_docx_layout(data):
                selected.add(asset['asset_id'])
    owners = selected | {a['asset_id'] for a in assets.values() if a.get('source_asset_id') in selected}
    pages = [p for p in bundle.get('pages', []) if p.get('asset_id') in owners]
    covered = {p.get('asset_id') for p in pages}
    missing = [sid for sid in selected if sid not in covered and not any(
        a['asset_id'] in covered and a.get('source_asset_id') == sid for a in assets.values())]
    if missing:
        raise ValueError('参考卷缺少页图，请重新解析原件')
    # Keep every physical page; payload capacity is measured in bytes, not pages.
    result, manifest, seen, total = [], [], set(), 0
    for page in pages:
        asset = assets.get(page.get('preview_asset_id'))
        identity = (page['asset_id'], page['page'])
        if identity in seen or not asset or asset.get('media_type') not in {'image/png', 'image/jpeg'}:
            raise ValueError('参考卷页图来源不完整或重复，请重新解析')
        seen.add(identity)
        data = store.read(asset['storage_key'])
        total += len(data)
        if hashlib.sha256(data).hexdigest() != asset['sha256']:
            raise ValueError('参考卷页图已变化，请重新解析')
        if total > settings.vision_max_bytes:
            raise ValueError('参考卷页图超过视觉读取容量，请分段上传')
        sid = f'reference-page:{page["asset_id"]}:{page["page"]}'
        result.append({'paragraph_id': sid, 'relationship_id': asset['asset_id'],
                       'sha256': asset['sha256'], 'media_type': asset['media_type'],
                       'data_base64': base64.b64encode(data).decode('ascii')})
        manifest.append({'source_id': sid, 'page': page['page'], 'asset_id': asset['asset_id']})
    return tuple(result), manifest


def validate_readings(payload, context):
    expected = {row['source_id']: row['page'] for row in context.get('reference_page_images', [])}
    if not expected:
        return payload
    readings = payload.get('visual_readings', [])
    if len(readings) != len(expected) or {r['source_id'] for r in readings} != set(expected):
        raise ValueError('REFERENCE_VISUAL_COVERAGE_INCOMPLETE')
    questions = {}

    def visit(question):
        questions[question['id']] = question
        for child in question.get('children', []):
            visit(child)

    for section in payload.get('sections', []):
        for question in section.get('questions', []):
            visit(question)
    result = {k: v for k, v in payload.items() if k != 'visual_readings'}
    result['unresolved'] = list(result.get('unresolved', []))
    for row in readings:
        page = expected[row['source_id']]
        for qid in row['question_ids']:
            if qid not in questions or page not in questions[qid].get('source_pages', []):
                raise ValueError('REFERENCE_VISUAL_QUESTION_BINDING_INVALID')
        if row['status'] != 'read':
            result['unresolved'].append({'field': f'pages.{page}.visual',
                                         'reason': '原卷该页图文或题目归属未确认，请对照原件核对'})
    return result
