"""Preserve original bytes and physical sources for the isolated parsing role."""
from __future__ import annotations

import hashlib
import io
import time

from PIL import Image
from services.template_search.storage import LEGACY_MEDIA, MEDIA_DOCX
from .source_conversion import docx_to_pdf, legacy_to_docx
from .source_coverage import docx_coverage
from .source_docx import docx_segments
from .source_pdf import ocr_image, pdf_pages, text_segments
from .source_review import has_complex_docx_layout, visual_source


def _converted_item(item):
    """Defensive fallback: a legacy document reached the bundle without upload conversion."""
    from pathlib import Path
    suffix = Path(item['filename']).suffix.lower()
    data = legacy_to_docx(item['bytes'], extension=suffix if suffix in {'.doc', '.rtf'} else '.doc')
    return {'filename': Path(item['filename']).stem + '.docx', 'bytes': data,
            'media_type': MEDIA_DOCX, 'converted_from': item['media_type']}


def prepare_source_bundle(prepared_files, template_id, file_store, *, include_reference_layout=True):
    """Input is storage.validate_files output, optionally with an already saved original_ref.

    Returned storage keys/text are server private. Only the isolated parser may receive
    source segments; assets need a teacher-gated public projection before UI use.
    """
    assets, pages, segments, errors, original_assets, rendered_pdfs = [], [], [], [], [], {}
    warnings = []
    deadline = time.monotonic() + 300
    for index, item in enumerate(prepared_files, 1):
        if item['media_type'] in LEGACY_MEDIA:
            item = _converted_item(item)
        data, media = item['bytes'], item['media_type']
        prefix = f'f{index}-{hashlib.sha256(data).hexdigest()[:10]}'
        original = item.get('original_ref') or file_store.save(
            template_id, item['filename'], data, media)
        if original.get('sha256') != hashlib.sha256(data).hexdigest():
            raise ValueError('原件字节与已保存来源哈希不一致')
        original = {**original, 'role': 'original'}
        assets.append(original)
        original_assets.append(original)
        try:
            if media == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
                data = docx_to_pdf(data, timeout_seconds=min(90, deadline - time.monotonic()))
                rendered_pdfs[original['asset_id']] = data
                coverage = docx_coverage(item['bytes'], data)
                if coverage.get('warning'):
                    warnings.append({'code': 'DOCX_RENDER_TEXT_PARTIAL', 'file_index': index,
                                     'message': coverage['warning'],
                                     'text_coverage': coverage['text_coverage']})
                source_ref = {**file_store.save(template_id, f'{prefix}-original-preview.pdf', data),
                              'role': 'document_pdf', 'source_asset_id': original['asset_id']}
                assets.append(source_ref)
            elif media == 'application/pdf':
                source_ref = original
            else:
                with Image.open(io.BytesIO(data)) as image:
                    if image.width * image.height > 40_000_000:
                        raise ValueError('原件图片尺寸超过安全范围')
                    image.load()
                    converted = io.BytesIO()
                    image.convert('RGB').save(converted, format='PNG')
                    width, height = image.size
                text = ocr_image(converted.getvalue(), deadline)
                current = text_segments(text, original['asset_id'], 1, prefix)
                current.append(visual_source(original['asset_id'], 1, original['asset_id'], prefix))
                if not text:
                    errors.append({'code': 'IMAGE_TEXT_UNREADABLE', 'file_index': index,
                                   'message': '图片未提取到可读文字，不能宣称完整解析'})
                segments.extend(current)
                pages.append({'asset_id': original['asset_id'], 'page': 1,
                    'preview_asset_id': original['asset_id'], 'width': width, 'height': height,
                    'source_ids': [value['source_id'] for value in current], 'ocr_used': True})
                continue
            page_rows, source_rows, extra_assets, page_errors = pdf_pages(
                data, source_ref, template_id, file_store, deadline=deadline, prefix=prefix,
                text_from_docx=media == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document')
            if media == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
                source_rows, docx_assets, docx_errors = docx_segments(item['bytes'], data,
                    original, source_ref, source_rows, extra_assets, template_id, file_store, prefix, deadline)
                extra_assets.extend(docx_assets)
                page_errors.extend(docx_errors)
                for page in page_rows:
                    page['source_ids'] = [source['source_id'] for source in source_rows
                                          if source['page'] == page['page']]
            needs_visual = media == 'application/pdf' or has_complex_docx_layout(item['bytes'])
            if needs_visual:
                for page in page_rows:
                    visual = visual_source(page['asset_id'], page['page'], page['preview_asset_id'], prefix)
                    source_rows.append(visual)
                    page['source_ids'].append(visual['source_id'])
            pages.extend(page_rows)
            segments.extend(source_rows)
            assets.extend(extra_assets)
            errors.extend(page_errors)
        except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
            errors.append({'code': 'SOURCE_PREPROCESS_FAILED', 'file_index': index, 'message': str(exc)})
    return finish_bundle(prepared_files, template_id, file_store, include_reference_layout, deadline,
                         assets, pages, segments, errors, original_assets, rendered_pdfs, warnings)


def finish_bundle(prepared_files, template_id, file_store, include_reference_layout, deadline,
                  assets, pages, segments, errors, original_assets, rendered_pdfs, warnings):
    if len(segments) > 12000:
        raise ValueError('原件来源段超过12000，不能静默截断，请拆分原卷')
    layout = None
    if include_reference_layout:
        from services.reference_layout.assemble import build_reference_layout
        try:
            layout, layout_assets = build_reference_layout(prepared_files, original_assets, file_store,
                template_id, pages, max(1, int(deadline-time.monotonic())), rendered_pdfs, assets)
            assets.extend(layout_assets)
        except (ValueError, RuntimeError, TimeoutError, OSError) as exc:
            layout = {'schema_version': 1, 'version': 1, 'status': 'REVIEW_REQUIRED',
                'source_files': [{'asset_id': source['asset_id'], 'sha256': source['sha256'],
                                  'filename': source['filename']} for source in original_assets],
                'source_sha256': '', 'layout_hash': '', 'pages': [], 'question_bindings': [],
                'issues': [{'code': 'LAYOUT_EXTRACTION_FAILED', 'detail': type(exc).__name__}]}
    return {'schema_version': 1, 'assets': assets, 'pages': pages, 'segments': segments,
            'reference_layout': layout,
            'errors': errors, 'warnings': warnings, 'complete': bool(pages and segments and not errors),
            'manual_check_required': True}
