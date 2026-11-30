"""Explicit font discovery and writable caches for isolated document rendering."""
import os
from pathlib import Path
from xml.sax.saxutils import escape


def _aliases() -> str:
    # Exact named fonts must resolve to their actual family on the render host.
    # Generic CSS families remain the renderer's responsibility.
    return ''


def font_environment(root: Path) -> dict[str, str]:
    candidates = [Path('/System/Library/Fonts'), Path('/System/Library/Fonts/Supplemental'),
        Path('/Library/Fonts'), Path('/usr/share/fonts'), Path('/usr/local/share/fonts')]
    # Downloaded Apple font assets are outside the standard Fonts directories.
    # Include only the installed Kai collection, not arbitrary user directories.
    candidates += [p.parent for p in Path('/System/Library/AssetsV2').glob(
        'com_apple_MobileAsset_Font*/*.asset/AssetData/Kaiti.ttc')]
    wps_fonts = Path('/Applications/wpsoffice.app/Contents/Resources/office6/fonts')
    if wps_fonts.is_dir():
        candidates.append(wps_fonts)
    if os.getenv('ZHIJUAN_DOCUMENT_FONT_DIR'):
        from .font_staging import stage_fonts
        candidates.append(stage_fonts(os.environ['ZHIJUAN_DOCUMENT_FONT_DIR'], root))
    directories = [path for path in candidates if path.is_dir()]
    if not directories:
        raise RuntimeError('文档转换未找到字体目录，不能生成不完整原件预览')
    cache = root / 'font-cache'
    cache.mkdir()
    entries = ''.join(f'<dir>{escape(str(path))}</dir>' for path in directories)
    config = root / 'fonts.conf'
    config.write_text('<?xml version="1.0"?><fontconfig>' + entries +
        f'<cachedir>{escape(str(cache))}</cachedir>' + _aliases() + '</fontconfig>')
    return {'FONTCONFIG_FILE': str(config), 'FONTCONFIG_PATH': str(root),
            'XDG_CACHE_HOME': str(cache)}
