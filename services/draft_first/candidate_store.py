"""Externalized JSON storage for raw draft candidates outside generation_jobs.snapshot."""
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile


def _store_root(root=None):
    configured = root or os.getenv('ZHIJUAN_DRAFT_CANDIDATE_DIR')
    if configured:
        return Path(configured).resolve()
    return (Path(__file__).resolve().parents[2] / '.runtime' / 'draft-candidates').resolve()


def _safe_job_dir(base, job):
    safe = re.sub(r'[^A-Za-z0-9._-]', '_', str((job or {}).get('job_id') or 'job'))[:96] or 'job'
    return base / safe


def save_candidate(job, payload, *, root=None):
    """Persist candidate JSON with atomic write and return lightweight snapshot reference."""
    if payload is None:
        return None
    raw = json.dumps(payload, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    digest = sha256(raw).hexdigest()
    base = _store_root(root)
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(base, 0o700)
    folder = _safe_job_dir(base, job)
    folder.mkdir(mode=0o700, exist_ok=True)
    os.chmod(folder, 0o700)
    attempt_no = len((job or {}).get('attempts') or [])
    key = f'{folder.name}/attempt-{attempt_no}-{digest[:12]}.json'
    path = (base / key).resolve()
    if path.parent != folder.resolve() or (base / key).is_symlink():
        raise ValueError('候选初稿存储路径无效')
    if not (path.is_file() and sha256(path.read_bytes()).hexdigest() == digest):
        fd, temp = tempfile.mkstemp(prefix='.cand-', dir=folder)
        try:
            os.fchmod(fd, 0o600)
            with os.fdopen(fd, 'wb') as handle:
                handle.write(raw)
            os.replace(temp, path)
        except Exception:
            try:
                os.unlink(temp)
            except OSError:
                pass
            raise
    nodes = (payload.get('paper') or {}).get('nodes') if isinstance(payload, dict) and isinstance(payload.get('paper'), dict) else None
    return {'storage_key': key, 'sha256': digest, 'byte_length': len(raw), 'node_count': len(nodes) if isinstance(nodes, list) else 0}


def load_candidate(job, *, root=None):
    """Read externalized candidate JSON, falling back to inline snapshot candidate."""
    if not isinstance(job, dict):
        return None
    ref = job.get('candidate_ref')
    if isinstance(ref, dict) and isinstance(ref.get('storage_key'), str):
        base = _store_root(root)
        original = base / ref['storage_key']
        if original.is_symlink() or original.parent.is_symlink():
            raise ValueError('候选初稿文件不可信任')
        path = original.resolve()
        if base not in path.parents or not path.is_file():
            raise FileNotFoundError('候选初稿文件不存在')
        raw = path.read_bytes()
        if ref.get('sha256') and sha256(raw).hexdigest() != ref['sha256']:
            raise ValueError('候选初稿内容校验失败')
        return json.loads(raw.decode('utf-8'))
    return job.get('candidate')
