"""Isolated, non-networked DOCX rendering; no semantic exam parsing."""
from __future__ import annotations

from services.upload_limits import MAX_FILE_BYTES
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
import zipfile
from .source_fonts import font_environment


def _check_docx(data: bytes) -> None:
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if 'word/document.xml' not in archive.namelist():
            raise ValueError('DOCX缺少正文')
        if sum(item.file_size for item in archive.infolist()) > 80 * 1024 * 1024:
            raise ValueError('DOCX解包内容超过80MB')
        for name in archive.namelist():
            if 'vbaproject' in name.casefold():
                raise ValueError('不支持包含宏的参考卷')
            if name.endswith('.rels'):
                for item in ET.fromstring(archive.read(name)):
                    if item.get('TargetMode') == 'External' and not item.get('Type', '').endswith('/hyperlink'):
                        raise ValueError('原卷含外部链接资源，请先将图片等资源嵌入文档')
        document = ET.fromstring(archive.read('word/document.xml'))
        instructions = ' '.join(node.text or '' for node in document.iter()
                                if node.tag.endswith('}instrText')).upper()
        if any(word in instructions for word in ('INCLUDETEXT', 'INCLUDEPICTURE', 'DDEAUTO', 'DDE ')):
            raise ValueError('不支持包含外部内容字段的参考卷')


def check_docx_package(data: bytes) -> None:
    """Public entry: fail fast at upload instead of after a long parse attempt."""
    _check_docx(data)


def _quoted(path: Path) -> str:
    return '"' + str(path).replace('\\', '\\\\').replace('"', '\\"') + '"'


def isolated_command(executable: Path, directory: Path, arguments: list[str]) -> list[str]:
    """Keep converter away from user files, network and credentials."""
    if sys.platform == 'darwin':
        if os.environ.get('ZHIJUAN_OUTER_SANDBOX') == '1':
            # Already confined by the enclosing macOS sandbox-exec profile (which forbids nested sandbox_apply).
            return [str(executable), *arguments]
        sandbox = shutil.which('sandbox-exec')
        if not sandbox:
            raise RuntimeError('DOCX转换缺少本地隔离运行器')
        # The bundled executable may be a wrapper referring to sibling native libraries.
        runtime_root = executable.resolve().parents[2]
        runtime_read = []
        if runtime_root.is_relative_to(Path.home()) and runtime_root != Path.home():
            runtime_read = [f'(allow file-read* (subpath {_quoted(runtime_root)}))']
        elif executable.resolve().is_relative_to(Path.home()):
            runtime_read = [f'(allow file-read* (literal {_quoted(executable.resolve())}))']
        profile = '\n'.join(['(version 1)', '(allow default)', '(deny network*)',
            f'(deny file-read* (subpath {_quoted(Path.home())}))',
            '(allow file-read-metadata)',
            *runtime_read,
            f'(allow file-read* (subpath {_quoted(directory)}))',
            '(deny file-write*)', '(allow file-write* (literal "/dev/null"))',
            f'(allow file-write* (subpath {_quoted(directory)}))'])
        return [sandbox, '-p', profile, str(executable), *arguments]
    if sys.platform.startswith('linux'):
        sandbox = shutil.which('bwrap')
        if not sandbox:
            raise RuntimeError('DOCX转换需要bubblewrap隔离运行器，未启用不安全回退')
        command = [sandbox, '--die-with-parent', '--unshare-net', '--proc', '/proc', '--dev', '/dev']
        for path in ('/usr', '/lib', '/lib64', '/etc/fonts', '/etc/ld.so.cache'):
            if Path(path).exists():
                command += ['--ro-bind', path, path]
        if not str(executable.resolve()).startswith('/usr/'):
            runtime_root = str(executable.resolve().parents[2])
            command += ['--ro-bind', runtime_root, runtime_root]
        return [*command, '--bind', str(directory), str(directory), str(executable), *arguments]
    raise RuntimeError('当前平台没有已验证的隔离DOCX转换器')


def _soffice() -> Path:
    configured = os.getenv('ZHIJUAN_SOFFICE_PATH') or shutil.which('soffice')
    if not configured or not Path(configured).is_file():
        raise RuntimeError('缺少LibreOffice转换器')
    return Path(configured).resolve()


def _isolated_profile(root: Path) -> Path:
    profile = root / 'profile'
    profile.mkdir()
    (profile / 'registrymodifications.xcu').write_text(
        '<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry">'
        '<item oor:path="/org.openoffice.Office.Common/Security/Scripting">'
        '<prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop>'
        '</item></oor:items>')
    return profile


def legacy_to_pptx(data: bytes, *, timeout_seconds: float = 120) -> bytes:
    return _convert_legacy(data, '.ppt', 'pptx:Impress MS PowerPoint 2007 XML', timeout_seconds)


def _convert_legacy(data, extension, target_filter, timeout_seconds):
    suffix = target_filter.split(':', 1)[0]
    executable = _soffice()
    with tempfile.TemporaryDirectory(prefix='zhijuan-legacy-') as temporary:
        root = Path(temporary).resolve()
        source = root / ('input' + extension)
        source.write_bytes(data)
        profile = _isolated_profile(root)
        arguments = [f'-env:UserInstallation={profile.as_uri()}', '--headless', '--norestore',
            '--convert-to', target_filter, '--outdir', str(root), str(source)]
        env = {'PATH': os.environ.get('PATH', ''), 'HOME': str(root), 'TMPDIR': str(root),
               'LANG': 'en_US.UTF-8'}
        env.update(font_environment(root))
        try:
            result = subprocess.run(isolated_command(executable, root, arguments), cwd=root,
                env=env, capture_output=True, timeout=timeout_seconds, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f'旧版格式转换超时，请另存为 .{suffix} 后重新上传') from exc
        output = root / ('input.' + suffix)
        if result.returncode or not output.is_file():
            raise ValueError(f'旧版格式转换失败，请另存为 .{suffix} 后重新上传')
        if output.stat().st_size > MAX_FILE_BYTES:
            raise ValueError('转换后文件超过 50MB，请拆分后上传')
        return output.read_bytes()


def legacy_to_docx(data: bytes, *, extension: str = '.doc', timeout_seconds: float = 120) -> bytes:
    """Convert Word 97-2003 .doc / RTF to DOCX, isolated and without network.

    The teacher never has to install Word or convert by hand; every failure is a
    loud, actionable rejection instead of a stalled parse.
    """
    extension = extension if extension.lower() in {'.doc', '.rtf'} else '.doc'
    converted = _convert_legacy(data, extension, 'docx:MS Word 2007 XML', timeout_seconds)
    try:
        _check_docx(converted)
    except (ValueError, OSError, zipfile.BadZipFile) as exc:
        raise ValueError(f'转换结果不是可用的 DOCX：{exc}') from exc
    return converted


def docx_to_pdf(data: bytes, *, timeout_seconds: float = 90, exact_fonts: bool = False,
                font_warnings: list[str] | None = None) -> bytes:
    _check_docx(data)
    executable = _soffice()
    with tempfile.TemporaryDirectory(prefix='zhijuan-document-') as temporary:
        root = Path(temporary).resolve()
        (root / 'input.docx').write_bytes(data)
        profile = _isolated_profile(root)
        pdf_filter = 'pdf:writer_pdf_Export:' + json.dumps({
            'UseLosslessCompression': {'type':'boolean','value':'true'},
            'ReduceImageResolution': {'type':'boolean','value':'false'}}, separators=(',', ':'))
        arguments = [f'-env:UserInstallation={profile.as_uri()}', '--headless', '--norestore',
            '--convert-to', pdf_filter, '--outdir', str(root), str(root / 'input.docx')]
        env = {'PATH': os.environ.get('PATH', ''), 'HOME': str(root), 'TMPDIR': str(root),
               'LANG': 'en_US.UTF-8'}
        env.update(font_environment(root))
        if exact_fonts:
            from .font_requirements import assert_render_fonts
            assert_render_fonts(data, env)
        elif font_warnings is not None:
            from .font_requirements import fallback_warnings
            font_warnings.extend(fallback_warnings(data, env))
        try:
            result = subprocess.run(isolated_command(executable, root, arguments), cwd=root,
                env=env, capture_output=True, timeout=timeout_seconds, check=False)
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError('DOCX隔离转换失败或超时') from exc
        output = root / 'input.pdf'
        if result.returncode or not output.is_file() or output.stat().st_size > MAX_FILE_BYTES:
            raise RuntimeError('DOCX未能生成大小合法的完整PDF预览')
        pdf = output.read_bytes()
        if not pdf.startswith(b'%PDF-'):
            raise RuntimeError('DOCX转换结果不是PDF')
        return pdf
