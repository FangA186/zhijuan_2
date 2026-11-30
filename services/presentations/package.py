"""Paths for the project-local, versioned PPT Master installation."""
import json
from pathlib import Path
import subprocess

ROOT = Path(__file__).resolve().parents[2]
LOCK = json.loads((ROOT / 'install/ppt-master.lock.json').read_text())
RUNTIME = ROOT / '.runtime/ppt-master' / LOCK['commit']
SKILL = RUNTIME / LOCK['skill_path']
PYTHON = RUNTIME / 'venv/bin/python3'


def installed():
    try:
        return (json.loads((RUNTIME / 'installed.json').read_text()) == LOCK
                and PYTHON.is_file() and all((SKILL / path).is_file() for path in (
                    'SKILL.md', 'scripts/attribution_guard.py', 'scripts/svg_to_pptx.py',
                    'workflows/profiles/quick-generate.md')))
    except (OSError, ValueError):
        return False


def verify():
    if not installed():
        raise ValueError('PPT_MASTER_NOT_INSTALLED')
    subprocess.run([str(PYTHON), '-I', str(SKILL / 'scripts/attribution_guard.py')],
                   cwd=SKILL, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=20, check=True,
                   env={'PATH': '/usr/bin:/bin', 'LANG': 'en_US.UTF-8'})
