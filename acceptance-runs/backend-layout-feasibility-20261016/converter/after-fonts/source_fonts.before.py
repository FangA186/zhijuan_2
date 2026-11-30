"""Explicit font discovery and writable caches for isolated document rendering."""
import os
from pathlib import Path
from xml.sax.saxutils import escape


def font_environment(root: Path) -> dict[str, str]:
    candidates = [Path('/System/Library/Fonts'), Path('/System/Library/Fonts/Supplemental'),
        Path('/Library/Fonts'), Path('/usr/share/fonts'), Path('/usr/local/share/fonts')]
    if os.getenv('ZHIJUAN_DOCUMENT_FONT_DIR'):
        candidates.append(Path(os.environ['ZHIJUAN_DOCUMENT_FONT_DIR']).resolve())
    directories = [path for path in candidates if path.is_dir()]
    if not directories:
        raise RuntimeError('文档转换未找到字体目录，不能生成不完整原件预览')
    cache = root / 'font-cache'
    cache.mkdir()
    entries = ''.join(f'<dir>{escape(str(path))}</dir>' for path in directories)
    aliases = ''.join(f'<alias><family>{name}</family><prefer><family>Songti SC</family>'
                     '<family>Noto Serif CJK SC</family><family>STHeiti</family></prefer></alias>'
                     for name in ('宋体', 'SimSun', 'NSimSun'))
    config = root / 'fonts.conf'
    config.write_text('<?xml version="1.0"?><fontconfig>' + entries +
        f'<cachedir>{escape(str(cache))}</cachedir>' + aliases + '</fontconfig>')
    return {'FONTCONFIG_FILE': str(config), 'FONTCONFIG_PATH': str(root),
            'XDG_CACHE_HOME': str(cache)}
