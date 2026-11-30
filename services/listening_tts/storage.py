"""Local-only storage for synthesized teacher listening audio (MP3)."""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / ".runtime" / "listening-audio"
MAX_BYTES = 80 * 1024 * 1024
SUFFIX = ".mp3"


class AudioStorageError(ValueError):
    """Audio bytes are too large or the storage key is unsafe."""


def _path(storage_key, root=None):
    name = str(storage_key or "").strip()
    if not name or "/" in name or "\\" in name or ".." in name or not name.endswith(SUFFIX):
        raise AudioStorageError("听力音频存储键无效")
    return Path(root or ROOT) / name


def save(storage_key, data, root=None):
    if not data or len(data) > MAX_BYTES:
        raise AudioStorageError("听力音频为空或超过大小上限")
    path = _path(storage_key, root)
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)
    return path


def read(storage_key, root=None):
    path = _path(storage_key, root)
    if not path.is_file():
        raise FileNotFoundError("听力音频不存在")
    return path.read_bytes()
