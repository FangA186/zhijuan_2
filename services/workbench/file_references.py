"""Explicit current-session file selections; names and extracted data never grant authority."""
import hashlib
import json

MAX_REFERENCES = 10


def reference_selection(ids=None, indexes=None, *, upload_count=None):
    ids, indexes = ([] if ids is None else ids), ([] if indexes is None else indexes)
    if not isinstance(ids, list) or not isinstance(indexes, list) or len(ids) + len(indexes) > MAX_REFERENCES:
        raise ValueError('文件引用最多10项')
    if any(not isinstance(value, str) or not value or len(value) > 200 or value.strip() != value for value in ids):
        raise ValueError('文件引用ID无效')
    if any(type(index) is not int or index < 0 or upload_count is None or index >= upload_count for index in indexes):
        raise ValueError('待上传文件引用索引无效')
    if len(set(ids)) != len(ids) or len(set(indexes)) != len(indexes):
        raise ValueError('文件引用不能重复')
    return list(ids), list(indexes)


def without_reference_labels(text, references):
    names = {ref.get(key) for ref in references or [] for key in ('name', 'mention_name')
             if isinstance(ref, dict) and isinstance(ref.get(key), str) and ref.get(key)}
    names |= {name.strip() for name in names if name.strip()}
    for name in sorted(names, key=len, reverse=True):
        text = text.replace('@' + name, ' ')
    return text



def has_substantive_instruction(text):
    """Only remaining teacher text is authority; whitespace and citation wrappers are not."""
    return any(character.isalnum() for character in text)


def bind_reference_digest(digest, ids):
    if not ids:
        return digest
    return hashlib.sha256(json.dumps([digest, {'referenced_file_ids': ids}],
                                    sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def set_file_references(job, message, references):
    if references:
        job['file_references'] = references
        job['file_references_digest'] = hashlib.sha256(
            json.dumps(references, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if message is not None:
            message['file_references'] = references
        if 'teacher_text' in job:
            job['teacher_text'] = without_reference_labels(job['teacher_text'], references)
