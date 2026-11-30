"""The current template-backed student Word and the identity of its inputs."""
from hashlib import sha256
from zipfile import BadZipFile

from lxml.etree import XMLSyntaxError
from services.requirements.catalogue import digest
from services.workbench.repository import WorkbenchConflict

from .docx_helpers import DOCX_MEDIA
from .layout_versions import RENDERER_VERSION
from .template_fonts import VERSION as FONT_VERSION

STRATEGY = 'canonical_student_word_v1'
PDF_MEDIA = 'application/pdf'


def public_content(content):
    from .repository_read import DraftReadMixin
    return DraftReadMixin._public_content(content)


def current_scoring(scoring, revision):
    return scoring if scoring and scoring.get('content_revision') == revision else None


def input_binding(source_hash, content, spec, scoring):
    scoring = current_scoring(scoring, content['revision'])
    # Customer confirmation appends an identical applied score plan with a new status and revision.
    score_data = ({k: v for k, v in scoring.items() if k not in {'revision', 'status'}}
                  if scoring and scoring.get('status') != 'NOT_APPLICABLE' else None)
    # A selected binding overlays layout_preferences after adoption. Native layout comes from source.
    native_spec = {k: v for k, v in spec.items() if k != 'layout_preferences'}
    return {'source_sha256': source_hash, 'content_revision': content['revision'],
            'content_hash': digest(public_content(content)), 'spec_hash': digest(native_spec),
            'header_revision': (spec.get('paper_header') or {}).get('revision'),
            'spec_revision': spec.get('revision'), 'scoring_hash': digest(score_data)}


def compile_student_word(source_hash, content, spec, scoring):
    from .word_inplace import RENDERER as inplace
    from .word_inplace.preview_v2 import RENDERER as fallback
    compiled = {'strategy': STRATEGY, 'renderer': RENDERER_VERSION,
                'font_profile_version': FONT_VERSION, 'word_renderers': [inplace, fallback],
                **input_binding(source_hash, content, spec, scoring)}
    return {**compiled, 'binding_hash': digest(compiled)}


def is_canonical(compiled):
    return (compiled or {}).get('strategy') == STRATEGY


def matches(compiled, source_hash, content, spec, scoring):
    return compiled == compile_student_word(source_hash, content, spec, scoring)


def native_style_content(content, teacher_format=None):
    result = public_content(content)
    result.pop('format', None)
    if teacher_format:
        result['format'] = teacher_format
        result['_native_teacher_format'] = True
    return result


def render_student_word(source, content, spec, scoring, assets, store, *, teacher_format=None):
    """Keep native placements, with the existing template-preserving role fallback."""
    from .word_inplace import InplaceUnsupported, build_inplace_word, structure_mismatch
    from .word_inplace.preview_v2 import preview_inplace_word

    content = native_style_content(content, teacher_format)
    scoring = current_scoring(scoring, content['revision'])
    try:
        built = build_inplace_word(source, content, spec, scoring, assets, store, show_scores=True)
        return built['docx']
    except InplaceUnsupported as exc:
        if not structure_mismatch(exc):
            raise ValueError('参考卷未通过原位预览安全校验。') from exc
    except (BadZipFile, XMLSyntaxError) as exc:
        raise ValueError('参考 Word 文件无法读取。') from exc
    result = preview_inplace_word(source, content, spec, scoring=scoring, assets=assets, store=store)
    return result['docx']


def read_candidate_asset(files, media, store):
    asset = (files or {}).get(media)
    if not asset:
        raise WorkbenchConflict('当前定稿候选文件缺失，请重新准备预览')
    try:
        raw = store.read(asset['storage_key'])
    except OSError as exc:
        raise WorkbenchConflict('当前定稿候选文件无法读取，请重新准备预览') from exc
    if sha256(raw).hexdigest() != asset['sha256']:
        raise WorkbenchConflict('当前定稿候选文件已变化，请重新准备预览')
    return raw


def candidate_files(result):
    files = {asset['media_type']: asset for asset in result.get('previews', [])}
    if set(files) != {DOCX_MEDIA, PDF_MEDIA} or files[DOCX_MEDIA]['sha256'] != result.get('candidate_sha256'):
        raise WorkbenchConflict('当前定稿候选缺少对应的 Word 或 PDF，请重新准备预览')
    return files


def current_candidate(layout, content, spec, scoring, store):
    from .layout_adoption_guard import read_frozen_layout_source
    if not layout or not is_canonical(layout.get('compiled')):
        raise WorkbenchConflict('请按当前内容与分值准备并采用定稿预览')
    source = layout['source']
    if not matches(layout['compiled'], source['sha256'], content, spec, scoring):
        raise WorkbenchConflict('初稿、卷头、排版或分值已变化，请重新准备定稿预览')
    read_frozen_layout_source(source, store)
    return layout['student_files']
