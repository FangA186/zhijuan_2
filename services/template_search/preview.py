"""Render an original PDF page as an inert PNG without a browser PDF plugin."""
import io
import os
import re
from pathlib import Path
import shutil
import subprocess
import tempfile

from pypdf import PdfReader
from .storage import MAX_FILE_BYTES


def render_pdf_page(content: bytes, page: int, *, timeout_seconds: float = 15) -> bytes:
    if not content.startswith(b'%PDF-') or len(content) > MAX_FILE_BYTES:
        raise ValueError('只能预览大小合法的PDF原件')
    try:
        document = PdfReader(io.BytesIO(content))
        if document.is_encrypted or not 1 <= page <= len(document.pages) <= 100:
            raise ValueError('PDF页码无效、页数超过100或文件已加密')
        box = document.pages[page - 1].mediabox
        if not all(1 <= float(size) <= 10000 for size in (box.width, box.height)):
            raise ValueError('PDF页面尺寸超出支持范围')
    except Exception as exc:
        raise ValueError('PDF页码或原件格式不支持预览') from exc
    executable = os.getenv('ZHIJUAN_PDFTOPPM_PATH') or shutil.which('pdftoppm')
    if not executable or not Path(executable).is_file():
        raise RuntimeError('PDF预览需要已安装的Poppler渲染器')
    with tempfile.TemporaryDirectory(prefix='zhijuan-pdf-preview-') as directory:
        root = Path(directory)
        source, output = root / 'original.pdf', root / 'page'
        source.write_bytes(content)
        # No provider keys, credentials or user filenames enter the renderer process.
        env = {'PATH': os.environ.get('PATH', ''), 'HOME': directory, 'TMPDIR': directory}
        try:
            result = subprocess.run([executable, '-f', str(page), '-l', str(page),
                '-singlefile', '-scale-to', '1600', '-png', str(source), str(output)],
                cwd=root, env=env, capture_output=True, timeout=timeout_seconds, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError('PDF页预览渲染失败或超时') from exc
        image = output.with_suffix('.png')
        diagnostics = result.stderr.decode('utf-8', errors='replace')
        if re.search(r'Missing language pack', diagnostics, re.I):
            raise RuntimeError('PDF字体映射数据缺失（Adobe CMap）；请修复服务器PDF渲染环境，原件无需重新上传')
        if re.search(r'Syntax Error|Missing language pack|Unknown font tag|No font in show|couldn.t find.*(?:font|CMap)', diagnostics, re.I):
            raise RuntimeError('PDF字体或页面内容未能完整渲染，请使用嵌入字体的原件或修复渲染环境')
        if result.returncode or not image.is_file() or image.stat().st_size > 12 * 1024 * 1024:
            raise RuntimeError('PDF页预览未生成完整图片')
        data = image.read_bytes()
        if not data.startswith(b'\x89PNG\r\n\x1a\n'):
            raise RuntimeError('PDF页预览格式不合法')
        return data
