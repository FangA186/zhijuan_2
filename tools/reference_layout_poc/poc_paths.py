"""Local POC paths and exact-source manifests; no production integration."""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
POC = ROOT / 'acceptance-runs/four-library-20261015/poc'
RUNTIME = Path('/Users/fangzengxing/.cache/codex-runtimes/codex-primary-runtime/dependencies')
BUNDLED_PYTHON = RUNTIME / 'python/bin/python3'
RENDERER = Path('/Users/fangzengxing/.codex/plugins/cache/openai-primary-runtime/documents/26.1013.11914/skills/documents/render_docx.py')
PADDLE_PYTHON = ROOT / '.runtime/layout-poc/venv/bin/python'


def sources():
    manifest = ROOT / 'acceptance-runs/four-library-20261015/input-manifest.json'
    items = json.loads(manifest.read_text())
    for item in items:
        path = ROOT / item['path']
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != item['sha256']:
            raise ValueError(f'Source hash changed: {path.name}')
    return items


def render_env():
    env = os.environ.copy()
    env.update(FONTCONFIG_FILE=str(ROOT / '.runtime/layout-poc/fonts.conf'),
               SAL_FONTPATH='/System/Library/Fonts/Supplemental',
               TMPDIR='/private/tmp', TEMP='/private/tmp', TMP='/private/tmp')
    return env


def progress(path, value):
    if path:
        Path(path).write_text(str(value))
