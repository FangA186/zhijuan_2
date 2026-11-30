"""Isolated layout-engine frame metadata, bound to exact inert object bytes."""
from pathlib import Path
import base64
import hashlib
import os
import shutil
import subprocess
import tempfile
from lxml import etree as ET
from services.template_documents.source_conversion import _check_docx, isolated_command
from services.template_documents.source_fonts import font_environment

D = 'urn:oasis:names:tc:opendocument:xmlns:drawing:1.0'
S = 'urn:oasis:names:tc:opendocument:xmlns:style:1.0'
OFFICE = 'urn:oasis:names:tc:opendocument:xmlns:office:1.0'
SVG = 'urn:oasis:names:tc:opendocument:xmlns:svg-compatible:1.0'


def layout_engine_frames(source, *, timeout_seconds=90):
    _check_docx(source)
    executable = Path(os.getenv('ZHIJUAN_SOFFICE_PATH') or shutil.which('soffice') or '').resolve()
    if not executable.is_file(): raise ValueError('NORMALIZATION_CONVERTER_UNAVAILABLE')
    with tempfile.TemporaryDirectory(prefix='zhijuan-frame-probe-') as temporary:
        directory = Path(temporary).resolve(); (directory / 'input.docx').write_bytes(source)
        profile = directory / 'profile'; profile.mkdir()
        (profile / 'registrymodifications.xcu').write_text(
            '<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry">'
            '<item oor:path="/org.openoffice.Office.Common/Security/Scripting">'
            '<prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>')
        arguments = [f'-env:UserInstallation={profile.as_uri()}', '--headless', '--norestore',
            '--convert-to', 'fodt:OpenDocument Text Flat XML', '--outdir', str(directory), str(directory / 'input.docx')]
        env = {'PATH': os.environ.get('PATH', ''), 'HOME': str(directory), 'TMPDIR': str(directory), 'LANG': 'en_US.UTF-8'}
        env.update(font_environment(directory))
        result = subprocess.run(isolated_command(executable, directory, arguments), cwd=directory,
            env=env, capture_output=True, timeout=timeout_seconds, check=False)
        path = directory / 'input.fodt'
        if result.returncode or not path.is_file() or path.stat().st_size > 80_000_000:
            raise ValueError('NORMALIZATION_FRAME_EXPORT_FAILED')
        root = ET.fromstring(path.read_bytes(), ET.XMLParser(resolve_entities=False, no_network=True))
    styles = {node.get('{%s}name' % S): node for node in root.iter('{%s}style' % S)}
    frames = []
    for frame in root.iter('{%s}frame' % D):
        style = styles.get(frame.get('{%s}style-name' % D))
        properties = style.find('{%s}graphic-properties' % S) if style is not None else None
        for child in frame:
            binary = child.find('{%s}binary-data' % OFFICE)
            if child.tag not in {'{%s}object-ole' % D, '{%s}image' % D} or binary is None: continue
            data = base64.b64decode(''.join(binary.itertext()), validate=False)
            frames.append({'payload_sha256': hashlib.sha256(data).hexdigest(),
                'kind': ET.QName(child).localname, 'width': frame.get('{%s}width' % SVG),
                'height': frame.get('{%s}height' % SVG), 'frame_attributes': dict(frame.attrib),
                'graphic_properties': dict(properties.attrib) if properties is not None else {}})
    return {'source_sha256': hashlib.sha256(source).hexdigest(), 'frames': frames}
