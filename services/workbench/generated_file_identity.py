"""Immutable output identities keep prior files intact when student content changes."""
import hashlib
import re
from uuid import NAMESPACE_URL,uuid5


def generated_file_identity(job_id, audience, extension, data):
    sha = hashlib.sha256(data).hexdigest()
    return str(uuid5(NAMESPACE_URL,f'zhijuan-generated:{job_id}:{audience}:{extension}:{sha}')),sha


def matches_generated_file(file, job_id, extension, expected_sha):
    sha = file.get('content_sha256')
    if sha is None:
        return file.get('id') == str(uuid5(NAMESPACE_URL,f'zhijuan-generated:{job_id}:student:{extension}'))
    if not isinstance(sha,str) or not re.fullmatch('[0-9a-f]{64}',sha) or sha != expected_sha:
        return False
    return file.get('id') == str(uuid5(NAMESPACE_URL,f'zhijuan-generated:{job_id}:student:{extension}:{sha}'))
