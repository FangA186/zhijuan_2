"""Current teacher workflow: uploaded originals only; external reference search is paused."""
SEARCH_ENABLED = False


class SearchDisabled(ValueError):
    code = 'REFERENCE_SEARCH_DISABLED'


class UploadedReferenceRequired(ValueError):
    code = 'REFERENCE_UPLOAD_REQUIRED'


def require_search_enabled():
    if not SEARCH_ENABLED:
        raise SearchDisabled('参考卷查找暂时关闭，请上传参考卷并确认完整结构。')


def require_uploaded_reference(snapshot):
    if not isinstance(snapshot, dict) or snapshot.get('source_kind') != 'upload':
        raise UploadedReferenceRequired('REFERENCE_UPLOAD_REQUIRED: 请上传完整参考卷，搜索来源不能用于当前命题。')
