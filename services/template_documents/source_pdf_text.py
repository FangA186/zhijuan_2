"""Reading-order PDF text from the same Poppler family as the page renderer."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


def pdf_text_pages(data: bytes, count: int):
    executable = os.getenv('ZHIJUAN_PDFTOTEXT_PATH') or shutil.which('pdftotext')
    if not executable or not Path(executable).is_file():
        raise RuntimeError('PDF按版面提取需要配置Poppler pdftotext，未使用可能错序的字符流回退')
    with tempfile.TemporaryDirectory(prefix='zhijuan-source-text-') as directory:
        root = Path(directory)
        original, output = root / 'source.pdf', root / 'source.txt'
        original.write_bytes(data)
        env = {'PATH': os.environ.get('PATH', ''), 'HOME': directory, 'TMPDIR': directory}
        try:
            result = subprocess.run([executable, '-layout', '-enc', 'UTF-8', str(original), str(output)],
                                    cwd=root, env=env, capture_output=True, timeout=30)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError('PDF文字版面提取失败或超时') from exc
        if result.returncode or not output.is_file() or output.stat().st_size > 2_000_000:
            raise RuntimeError('PDF文字版面提取未生成有效结果')
        pages = output.read_text(encoding='utf-8').split('\f')
        if pages and not pages[-1].strip():
            pages.pop()
        if len(pages) != count:
            raise RuntimeError('PDF文字页数与原件页数不一致，不能静默省略')
        return pages
