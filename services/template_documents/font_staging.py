"""Stage administrator-configured font files inside the converter sandbox."""
from pathlib import Path
import shutil


def stage_fonts(source, root, *, name='configured-fonts'):
    source = Path(source).resolve()
    if not source.is_dir():
        raise ValueError('服务器字体目录不存在：请检查 ZHIJUAN_DOCUMENT_FONT_DIR')
    destination = root / name
    destination.mkdir()
    files = sorted(p for p in source.rglob('*') if p.is_file() and p.suffix.lower() in {'.ttf','.ttc','.otf'})
    if len(files) > 500 or sum(p.stat().st_size for p in files) > 512 * 1024 * 1024:
        raise ValueError('服务器字体目录超过 500 文件或 512MB，请配置专用字库目录')
    for index, path in enumerate(files):
        shutil.copyfile(path, destination / (str(index) + path.suffix.lower()))
    return destination
