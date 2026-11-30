"""Locate verified bundled Office skills, including Electron ASAR virtual paths."""
import json
import os
import struct
from pathlib import Path

SKILLS = ('office', 'office-docx', 'office-pptx', 'office-xlsx')
PACKAGE = 'dsh/node_modules/@deepseek-ai/dsh-skill-office/assets'


class OfficeResourcesUnavailable(RuntimeError):
    code = 'DSH_OFFICE_RESOURCES_UNAVAILABLE'


def _valid(data):
    return data.startswith(b'---') and b'name:' in data and b'description:' in data


def _directory_valid(root):
    return all((root / skill / 'SKILL.md').is_file() and
               _valid((root / skill / 'SKILL.md').read_bytes()) for skill in SKILLS)


def _archive_valid(archive):
    # Read only the four known skill entries; never unpack or execute archive code.
    with archive.open('rb') as stream:
        prefix = stream.read(16)
        if len(prefix) != 16:
            return False
        _, header_size, _, size = struct.unpack('<IIII', prefix)
        total = archive.stat().st_size
        base = 8 + header_size
        if not 0 < size <= 64 * 1024 * 1024 or size + 16 > base or base > total:
            return False
        header = json.loads(stream.read(size))
        for skill in SKILLS:
            entry = header
            for part in f'{PACKAGE}/{skill}/SKILL.md'.split('/'):
                entry = entry['files'][part]
            if entry.get('link') or entry.get('unpacked'):
                return False
            offset, length = int(entry['offset']), int(entry['size'])
            if offset < 0 or not 0 < length <= 1024 * 1024 or base + offset + length > total:
                return False
            stream.seek(base + offset)
            if not _valid(stream.read(length)):
                return False
        return True


def office_configuration(dsh_bin=None):
    binary = Path(dsh_bin or os.getenv('ZHIJUAN_DSH_BIN') or
                  '/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh').resolve()
    try:
        resources = binary.parents[3]
        runtime = resources / 'runtime/primary-runtime'
        if not binary.is_file() or not (runtime / 'dependencies/node/bin/node').is_file():
            raise OfficeResourcesUnavailable('DSH Office runtime is unavailable')
        candidates = (resources / 'runtime/office-skills', resources / 'app.asar.unpacked' / PACKAGE)
        assets = next((p for p in candidates if _directory_valid(p)), None)
        archive = resources / 'app.asar'
        if assets is None and archive.is_file() and _archive_valid(archive):
            # DSH's Electron launcher reads this virtual path via its ASAR-aware fs.
            assets = archive / PACKAGE
        if assets is None:
            raise OfficeResourcesUnavailable('DSH Office skill resources are unavailable')
        return runtime, assets
    except OfficeResourcesUnavailable:
        raise
    except (OSError, ValueError, KeyError, TypeError, IndexError, struct.error) as exc:
        raise OfficeResourcesUnavailable('DSH Office resource validation failed') from exc


def bundled_version(dsh_bin=None):
    """Read the installed bundle manifest instead of claiming a historical version."""
    binary = Path(dsh_bin or os.getenv('ZHIJUAN_DSH_BIN') or
                  '/Applications/DeepSeek Harness.app/Contents/Resources/runtime/cli/bin/dsh').resolve()
    try:
        manifest = binary.parents[3] / 'runtime/primary-runtime/runtime.json'
        value = json.loads(manifest.read_text()).get('desktopVersion')
        import re
        return value if isinstance(value, str) and re.fullmatch(r'[0-9A-Za-z.+-]{1,60}', value) else 'unknown'
    except (OSError, ValueError, TypeError, IndexError):
        return 'unknown'
