"""Shared inert env loading for managed services and local launch tools."""
import os
from pathlib import Path
from typing import Iterable


def parse_env_key_value(text: str) -> dict[str, str]:
    """Parse data only: no shell evaluation or interpolation, preserving value spaces."""
    values = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith('#') or '=' not in line:
            continue
        key, value = line.split('=', 1)
        key = key.strip()
        if key:
            values[key] = value.strip()
    return values


def load_env_files(paths: Iterable[Path]) -> dict[str, str]:
    """Existing process environment wins; first file wins across files."""
    if os.getenv('ZHIJUAN_SKIP_DOTENV') == '1':
        return {}
    values = {}
    for path in paths:
        if not path.is_file():
            continue
        for key, value in parse_env_key_value(path.read_text(encoding='utf-8')).items():
            os.environ.setdefault(key, value)
            values.setdefault(key, value)
    return values
