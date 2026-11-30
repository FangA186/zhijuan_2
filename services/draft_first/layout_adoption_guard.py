"""Adoption binds the trusted review to the actual candidate bytes and revision."""
from hashlib import sha256
from services.workbench.repository import WorkbenchConflict


def preview_ready_for_teacher(job):
    """A settled, mechanically checked pair of files can be confirmed by its teacher."""
    from .canonical_student_word import candidate_files, is_canonical

    result = job.get('result') or {}
    if job.get('status') not in {'COMPLETED', 'FAILED', 'PAUSED'}:
        return False
    if not is_canonical(result.get('compiled')) or (result.get('quality') or {}).get('status') != 'PASS':
        return False
    review = result.get('visual_review') or {}
    candidate = result.get('candidate_sha256')
    if not candidate or review.get('candidate_sha256') != candidate:
        return False
    if review.get('content_revision') != job['input']['content']['revision']:
        return False
    try:
        candidate_files(result)
    except WorkbenchConflict:
        return False
    return True


def assert_reviewed_artifact(job, content_revision, store):
    result = job.get('result') or {}
    review = result.get('visual_review') or {}
    asset = next((item for item in result.get('previews', [])
                  if item.get('media_type') == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'), None)
    candidate = result.get('candidate_sha256')
    if (not asset or not candidate or review.get('candidate_sha256') != candidate
            or review.get('content_revision') != content_revision or asset.get('sha256') != candidate):
        raise WorkbenchConflict('复核与当前候选文件或内容版本不一致，请重新核对')
    try:
        raw = store.read(asset['storage_key'])
    except OSError as exc:
        raise WorkbenchConflict('候选 Word 无法读取，请重新准备预览') from exc
    if sha256(raw).hexdigest() != candidate:
        raise WorkbenchConflict('候选Word文件已改变，不能采用旧复核')


def read_frozen_layout_source(source, store):
    try:
        raw = store.read(source['storage_key'])
    except OSError as exc:
        raise WorkbenchConflict('冻结原 Word 无法读取，请恢复参考卷') from exc
    if sha256(raw).hexdigest() != source['sha256']:
        raise WorkbenchConflict('冻结原Word文件已改变，请重新确认参考卷')
    return raw


def assert_canonical_candidate(job, spec, scoring, store):
    from .canonical_student_word import (
        PDF_MEDIA, candidate_files, is_canonical, matches, read_candidate_asset,
    )
    data, result = job['input'], job['result']
    compiled, source, content = result['compiled'], data['source'], data['content']
    if data.get('scoring_not_applicable'):
        scoring = None
    profile = (spec.get('layout_preferences') or {}).get('layout_profile') or {}
    expected_hash = (profile.get('source') or {}).get('converted_sha256')
    if expected_hash and expected_hash != source['sha256']:
        raise WorkbenchConflict('参考 Word 已变化，请准备当前来源的预览')
    if not is_canonical(compiled) or not matches(compiled, source['sha256'], content, spec, scoring):
        raise WorkbenchConflict('预览的渲染版本、卷头或分值已变化，请重新准备定稿预览')
    assert_reviewed_artifact(job, content['revision'], store)
    read_frozen_layout_source(source, store)
    files = candidate_files(result)
    read_candidate_asset(files, PDF_MEDIA, store)
    return files
