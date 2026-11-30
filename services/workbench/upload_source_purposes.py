"""Workbench-only physical validation and immutable primary/supplementary purposes."""
import hashlib
import json
from services.template_search.storage import validate_files, MAX_FILES, MAX_TOTAL_BYTES


def structure_indexes(indexes, file_count):
    if (not isinstance(indexes, list) or not indexes or len(indexes) > MAX_FILES
            or any(type(i) is not int or i < 0 or i >= file_count for i in indexes)
            or len(set(indexes)) != len(indexes)):
        raise ValueError('请至少选择一份参考卷；用途索引不能重复或越界')
    return sorted(indexes)


def validate_purposed_files(files, indexes):
    indexes = structure_indexes(indexes, len(files))
    if not files or len(files) > MAX_FILES:
        raise ValueError('每次上传1到10个文件')
    prepared = [validate_files([item])[0] for item in files]
    if sum(len(item['bytes']) for item in prepared) > MAX_TOTAL_BYTES:
        raise ValueError('单次上传总大小不得超过50MB')
    # Same physical rule as validate_files, on the primary set, without converting
    # legacy files a second time.
    primaries = [prepared[index] for index in indexes]
    image = [item['media_type'].startswith('image/') for item in primaries]
    if any(image) and not all(image):
        raise ValueError('请上传单个 PDF/DOCX，或按顺序上传多张图片')
    if not any(image) and len(primaries) > 1:
        raise ValueError('PDF/DOCX 仅支持单文件上传，多页图片请按顺序上传')
    return prepared, indexes


def purpose_digest(refs, source_revision):
    data = [[index, ref['asset_id'], ref['sha256'], ref['source_purpose']] for index, ref in enumerate(refs)]
    return hashlib.sha256(json.dumps([source_revision, data], sort_keys=True).encode()).hexdigest()


def bind_source_purposes(refs, indexes, source_revision):
    return [{**ref, 'source_purpose': 'template' if index in indexes else 'supplementary',
             'upload_index': index} for index, ref in enumerate(refs)]


def structure_file_refs(snapshot):
    refs = snapshot.get('file_refs', snapshot.get('source_files', []))
    if not any('source_purpose' in ref for ref in refs):
        return refs
    if any(ref.get('source_purpose') not in {'template', 'supplementary'} for ref in refs):
        raise ValueError('原件用途缺失或不明确')
    primary = [ref for ref in refs if ref['source_purpose'] == 'template']
    if not primary:
        raise ValueError('没有结构参考卷原件')
    return primary


def validate_purpose_snapshot(snapshot, job):
    refs = snapshot['file_refs']
    if (snapshot.get('source_revision') != job['source_revision']
            or purpose_digest(refs, job['source_revision']) != job.get('source_purpose_digest')
            or snapshot.get('source_purpose_digest') != job.get('source_purpose_digest')):
        raise ValueError('上传原件用途、SHA或版本已变化')
    if any(ref.get('upload_index') != index for index, ref in enumerate(refs)):
        raise ValueError('上传原始文件索引已变化')
    indexes = structure_indexes(job.get('structure_upload_indexes'), len(refs))
    if [index for index, ref in enumerate(refs) if ref.get('source_purpose') == 'template'] != indexes:
        raise ValueError('结构参考卷用途索引与原件不一致')
    structure_file_refs(snapshot)


def validate_purpose_bundle(job, bundle):
    expected = job.get('source_purpose_digest')
    if expected and bundle.get('source_purpose_digest') != expected:
        raise ValueError('原件解析包用途与当前任务不一致')


def current_upload_reference_indexes(job):
    return list(dict.fromkeys([*(job.get('referenced_upload_indexes') or []),
                              *(job.get('automatic_supplementary_indexes') or [])]))


def primary_original_assets(bundle):
    assets = [asset for asset in bundle.get('assets', []) if asset.get('role') == 'original']
    if any(asset.get('source_purpose') not in {None, 'template'} for asset in assets):
        raise ValueError('结构原件命名空间含补充资料')
    return assets
