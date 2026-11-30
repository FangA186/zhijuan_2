"""Stage only task-authorized source files read-only into the isolated workspace.

Files enter by real path under a configured root; bytes never become prompt prose,
and nothing from another task's answers/history is ever mounted.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path


def stage_materials(workspace: str, paths: tuple[str, ...], root: str) -> list[str]:
    if not paths:
        return []
    base = Path(root).resolve()
    target = Path(workspace) / "materials"
    staged: list[str] = []
    for raw in paths:
        src = Path(raw)
        src = (base / raw).resolve() if not src.is_absolute() else src.resolve()
        if not src.is_relative_to(base):
            raise ValueError("MATERIAL_PATH_OUTSIDE_ROOT")
        if not src.is_file():
            raise ValueError("MATERIAL_MISSING")
        target.mkdir(parents=True, exist_ok=True)
        dest = target / src.name
        shutil.copyfile(src, dest)
        os.chmod(dest, 0o444)
        staged.append(f"materials/{src.name}")
    return staged