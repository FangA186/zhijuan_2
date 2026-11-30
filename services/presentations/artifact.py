"""Publish a verified editable PPTX outside the agent's writable directory."""
import hashlib
import json
from io import BytesIO
import os
from pathlib import Path
import posixpath
import stat
from tempfile import NamedTemporaryFile
from uuid import UUID
from zipfile import BadZipFile, ZipFile

from lxml import etree as ET
from .package import ROOT

MEDIA = 'application/vnd.openxmlformats-officedocument.presentationml.presentation'
MAX_BYTES = 64 * 1024 * 1024
P = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'


def read_regular(path):
    with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), 'rb') as stream:
        s = os.fstat(stream.fileno())
        if not stat.S_ISREG(s.st_mode) or s.st_nlink != 1 or not 0 < s.st_size <= MAX_BYTES:
            raise ValueError('INVALID_PPTX_FILE')
        data = stream.read(MAX_BYTES + 1)
        if len(data) != s.st_size:
            raise ValueError('INVALID_PPTX_FILE')
        return data


def read_export(workspace, slide_count, *, template_hash=None):
    data = read_regular(workspace / 'result.pptx')
    receipt = workspace / 'deck/validation/result.report.json'
    if receipt.resolve() != receipt or receipt.stat().st_size > 4 * 1024**2:
        raise ValueError('INVALID_PPT_MASTER_RECEIPT')
    result = json.loads(read_regular(receipt))
    if (result.get('schema') != 'ppt-master.pptx-postflight-report.v1'
            or result.get('status') not in {'passed', 'passed-with-warnings'}
            or result.get('package', {}).get('slides') != slide_count
            or result.get('quality', {}).get('source_match') != 'passed'
            or result.get('export_policy', {}).get('project_svg_contract') != 'strict'
            or result.get('output', {}).get('bytes') != len(data)):
        raise ValueError('INVALID_PPT_MASTER_RECEIPT')
    if template_hash:
        manifest = workspace / 'deck/analysis/roundtrip_manifest.json'
        if manifest.resolve() != manifest or not manifest.is_file():
            raise ValueError('PRESENTATION_TEMPLATE_MISMATCH')
        source = json.loads(read_regular(manifest)).get('source', {})
        backing = workspace / 'deck/sources/source.pptx'
        if (backing.resolve() != backing or not backing.is_file() or
                hashlib.sha256(read_regular(backing)).hexdigest() != template_hash or
                source.get('sha256') != template_hash or result.get('checks', {}).get('quality_gate') != 'passed' or
                result.get('checks', {}).get('authoring_roundtrip') != 'materialized-from-flat-authoring'):
            raise ValueError('PRESENTATION_TEMPLATE_MISMATCH')
    return data


def _xml(z, part):
    root = ET.fromstring(z.read(part), parser=ET.XMLParser(resolve_entities=False, load_dtd=False, no_network=True))
    if root.getroottree().docinfo.doctype:
        raise ValueError('INVALID_PPTX_PACKAGE')
    return root


def validate(data, expected):
    try:
        with ZipFile(BytesIO(data)) as z:
            entries = z.infolist()
            names = z.namelist()
            if (len(entries) > 5000 or len(set(names)) != len(names)
                    or sum(e.file_size for e in entries) > 256 * 1024**2
                    or any(e.file_size > MAX_BYTES for e in entries)
                    or any('vbaproject' in n.lower() or 'oleobject' in n.lower() for n in names)):
                raise ValueError('INVALID_PPTX_PACKAGE')
            types = _xml(z, '[Content_Types].xml')
            if not any(t.get('PartName') == '/ppt/presentation.xml' and t.get('ContentType') ==
                       'application/vnd.openxmlformats-officedocument.presentationml.presentation.main+xml'
                       for t in types):
                raise ValueError('INVALID_PPTX_PACKAGE')
            if not any(r.get('Type', '').endswith('/officeDocument') and
                       r.get('Target', '').lstrip('/') == 'ppt/presentation.xml' for r in _xml(z, '_rels/.rels')):
                raise ValueError('INVALID_PPTX_PACKAGE')
            for name in names:
                if name.endswith('.rels'):
                    for rel in _xml(z, name):
                        if rel.get('TargetMode') == 'External' and not (
                            rel.get('Type', '').endswith('/hyperlink')
                            and rel.get('Target', '').startswith(('https://', 'http://', 'mailto:'))
                        ):
                            raise ValueError('INVALID_PPTX_PACKAGE')
            pres = _xml(z, 'ppt/presentation.xml')
            rels = {r.get('Id'): r for r in _xml(z, 'ppt/_rels/presentation.xml.rels')}
            slides = pres.findall(f'{P}sldIdLst/{P}sldId')
            if len(slides) != expected:
                raise ValueError('PPTX_SLIDE_COUNT_MISMATCH')
            seen = set()
            editable_text = False
            for slide in slides:
                rel = rels[slide.attrib[R + 'id']]
                target = rel.attrib['Target']
                path = posixpath.normpath(posixpath.join('ppt', target)).lstrip('/')
                if rel.get('Type') != R[1:-1] + '/slide' or not path.startswith('ppt/slides/') or path in seen:
                    raise ValueError('INVALID_PPTX_SLIDE')
                seen.add(path)
                xml = _xml(z, path)
                if xml.tag != P + 'sld':
                    raise ValueError('INVALID_PPTX_SLIDE')
                editable_text |= any(t.text for t in xml.iter(A + 't'))
            if not editable_text or z.testzip() is not None:
                raise ValueError('INVALID_EDITABLE_PPTX')
    except (BadZipFile, KeyError, ET.ParseError) as exc:
        raise ValueError('INVALID_PPTX_PACKAGE') from exc


def artifact_path(job_id):
    return ROOT / '.runtime/presentation-exports' / (str(UUID(job_id)) + '.pptx')


def publish(job_id, data, count):
    validate(data, count)
    dest = artifact_path(job_id)
    dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, delete=False) as tmp:
        try:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.replace(tmp.name, dest)
        finally:
            Path(tmp.name).unlink(missing_ok=True)
    return {'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)}
