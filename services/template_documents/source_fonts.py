"""Explicit font discovery and writable caches for isolated document rendering."""
import os
from pathlib import Path
from xml.sax.saxutils import escape


def _aliases() -> str:
    # accept appends fallbacks AFTER the requested face: installed originals win.
    # These do not rename font metadata; strict checks still detect substitutions.
    groups = [
        (('宋体', 'SimSun', 'NSimSun'), ('Songti SC', 'Noto Serif CJK SC')),
        (('楷体', 'KaiTi', '楷体_GB2312', 'KaiTi_GB2312'),
         ('Kaiti SC', 'HYKaiTiJ', 'Noto Serif CJK SC')),
        (('黑体', 'SimHei'), ('Heiti SC', 'Noto Sans CJK SC')),
        (('serif',), ('Songti SC', 'Noto Serif CJK SC')),
        (('sans-serif',), ('Heiti SC', 'Noto Sans CJK SC')),
    ]
    aliases = []
    for names, fallbacks in groups:
        for name in names:
            families = [other for other in names if other != name] + list(fallbacks)
            targets = ''.join(f'<family>{escape(face)}</family>' for face in families)
            aliases.append(f'<alias><family>{escape(name)}</family>'
                           f'<accept>{targets}</accept></alias>')
    return ''.join(aliases)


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
    # Never give the converter read access to HOME; copy only installed fonts.
    user_fonts = Path.home() / 'Library/Fonts'
    if user_fonts.is_dir():
        from .font_staging import stage_fonts
        candidates.append(stage_fonts(user_fonts, root, name='user-fonts'))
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
