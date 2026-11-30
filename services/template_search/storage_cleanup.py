"""Targeted asset rollback; never touches the reference paper's files."""
from pathlib import Path


def remove_asset(root: Path | str, storage_key: str) -> None:
    base = Path(root).resolve()
    path = Path(root) / storage_key
    if path.is_symlink():
        return
    resolved = path.resolve()
    if base in resolved.parents and resolved.is_file():
        resolved.unlink()
