"""Word-only layout job: trusted in-place replacement with no PDF conversion or model call."""
from copy import deepcopy
from .layout_checkpoint import render_checkpoint
from .layout_review_state import build_visual_review
from .word_inplace import InplaceUnsupported, build_inplace_word, structure_mismatch

WORD_ONLY_NOTICE = 'Word-only路径未做PDF转换与AI视觉复核；需在WPS打开核对页码与版式'
MODE = 'word_inplace_v1'


def _header_revision(spec):
    return ((spec or {}).get('paper_header') or {}).get('revision')


def run_word_only(job, data, source, store, update, drafts):
    """Replace old questions inside the frozen source copy and finish with REVIEW, never PASS."""
    from .canonical_student_word import current_scoring, native_style_content
    content = native_style_content(data['content'], data.get('teacher_document_format'))
    data = {**data, 'content': content, 'scoring': current_scoring(data.get('scoring'), content['revision'])}
    try:
        built = build_inplace_word(source, data['content'], data['spec'], data.get('scoring'),
                                   data.get('assets') or {}, store, show_scores=True)
        mode = MODE
    except InplaceUnsupported as exc:
        if not structure_mismatch(exc):
            return drafts.finish_layout(job, 'FAILED', '源卷安全校验未通过，不支持原位替换，未生成预览：' + str(exc)[:1200],
                                        {'word_only': True, 'unsupported': exc.reasons})
        built, mode = _preview_fallback(source, data, store)
        if built is None:
            return drafts.finish_layout(job, 'FAILED', '源卷结构暂不支持原位替换，未降级整卷重建：' + str(exc)[:1200],
                                        {'word_only': True, 'unsupported': exc.reasons})
    except (ValueError, KeyError, TypeError) as exc:
        return drafts.finish_layout(job, 'FAILED', '原位替换失败，未生成整卷重建文件：' + str(exc)[:1200],
                                    {'word_only': True})
    current = drafts.current_spec(job['session_id'])
    if _header_revision(current) != _header_revision(data['spec']):
        return drafts.finish_layout(
            job, 'FAILED', '卷头署名设置已变化，本次Word已过期；请按当前署名重新生成。',
            {'word_only': True, 'stale_header': True})
    preview = store.save('draft-layout-' + job['session_id'], 'layout-preview.docx', built['docx'])
    compiled = {'strategy': mode, 'renderer': built['artifact']['renderer'],
                'content_revision': built['artifact']['content_revision'],
                'plan_hash': built['artifact']['plan_hash'], 'plan': deepcopy(built['plan']),
                'spec_revision': (data['spec'] or {}).get('revision'),
                'header_revision': _header_revision(data['spec']), 'word_only': True}
    result = {'compiled': compiled, 'previews': [preview], 'quality': _quality(built['quality']),
              'candidate_sha256': preview['sha256'], 'word_only': True,
              'review_geometry': {'status': 'UNAVAILABLE', 'reason': 'Word-only未转PDF'}}
    visual = build_visual_review(status='REVIEW', applied_repair_rounds=0, issues=[],
                                 candidate_sha256=preview['sha256'],
                                 content_revision=data['content']['revision'], usage={},
                                 can_continue=False, blocked_reason=WORD_ONLY_NOTICE)
    job = update(**render_checkpoint(job, result, compiled, 0),
                 visual_review=visual, review_audit=[])
    return drafts.finish_layout(job, 'COMPLETED', None,
                                {**result, 'visual_review': visual, 'review_audit': []})


def _preview_fallback(source, data, store):
    """Structure mismatch: keep the source frame and map questions by order."""
    from .word_inplace.preview_v2 import RENDERER, preview_inplace_word
    try:
        result = preview_inplace_word(source, data['content'], data['spec'],
                                      scoring=data.get('scoring'), assets=data.get('assets') or {},
                                      store=store)
    except (ValueError, KeyError, TypeError):
        return None, None
    from hashlib import sha256
    import json
    source_sha = sha256(source).hexdigest()
    plan = {'strategy': 'word_inplace_v2', 'renderer': RENDERER,
            'content_revision': data['content']['revision'],
            'source_sha256': source_sha,
            'plan_hash': sha256(json.dumps([source_sha, data['content']['revision']]).encode()).hexdigest(),
            'page_fields': {'pending': []}}
    quality = {'status': 'REVIEW', 'issues': [], 'checks': 'word_inplace_v2', 'image_count': 0}
    return {'docx': result['docx'], 'quality': quality,
            'artifact': {'strategy': plan['strategy'], 'renderer': plan['renderer'],
                         'source_sha256': source_sha,
                         'content_revision': plan['content_revision'],
                         'plan_hash': plan['plan_hash'], 'page_fields_pending': []},
            'plan': plan}, 'word_inplace_v2'


def _quality(word_quality):
    """Add the UI-visible Word-only provenance without reusing PDF quality vocabulary."""
    return {**word_quality, 'checks': word_quality.get('checks') or '',
            'checks_id': 'word_only', 'page_count_format': None, 'source_pages': None,
            'output_pages': None, 'expected_images': word_quality.get('image_count', 0),
            'output_images': word_quality.get('image_count', 0),
            'wps_review': 'REQUIRED', 'visual_review': 'NOT_RUN',
            'fidelity_policy': 'major_layout_v1', 'reference_mode': 'questions'}
