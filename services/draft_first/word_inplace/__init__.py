"""In-place Word question replacement strategy (word_inplace_v1)."""
from hashlib import sha256
from .compile import InplaceUnsupported, RENDERER, compile_inplace_plan, validate_plan
from .render import render_inplace_docx
from .quality import assert_inplace_output


def structure_mismatch(exc):
    """True only for source/current section or question structure differences.

    Safety rejections (answer leaks, unsafe frames, footer text) must never be
    downgraded to the template-preserving fallback.
    """
    reasons = getattr(exc, 'reasons', None) or []
    if reasons and all(isinstance(item, dict) and item.get('reason') == '未识别到卷头标题' for item in reasons):
        return True
    for reason in reasons:
        if not isinstance(reason, dict):
            continue
        if str(reason.get('block_id', '')) == 'sections':
            return True
        text = str(reason.get('reason', ''))
        if '源卷大题' in text or '当前章节' in text:
            return True
    return False


def build_inplace_word(source, content, spec, scoring=None, assets=None, store=None,
                       proposal=None, *, confirmed=False, show_scores=False):
    """Compile, render and mechanically validate an in-place student Word file."""
    if assets is not None and not isinstance(assets, dict):
        raise ValueError('图片资产必须是当前会话资产映射')
    plan = compile_inplace_plan(source, content, spec, scoring=scoring, proposal=proposal)
    word = render_inplace_docx(source, plan, content, spec, scoring, assets or {}, store,
                               confirmed=confirmed, show_scores=show_scores)
    quality = assert_inplace_output(source, word, plan, content, spec, scoring, show_scores=confirmed or show_scores)
    from .floating_tables import aligned_floating_tables
    word = aligned_floating_tables(word)
    artifact = {'strategy': plan['strategy'], 'renderer': plan['renderer'],
                'source_sha256': plan['source_sha256'], 'content_revision': plan['content_revision'],
                'plan_hash': plan['plan_hash'], 'output_sha256': sha256(word).hexdigest(),
                'page_fields_pending': plan['page_fields'].get('pending')}
    return {'plan': plan, 'docx': word, 'quality': quality, 'artifact': artifact}
