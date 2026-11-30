"""Language-agnostic header/footer audit: every displayable fragment must resolve to a safe frame."""
from hashlib import sha256
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .errors import InplaceUnsupported
from .inventory import qn
from .header_footer_fields import _audit_paragraph, _fail, _local, _titles

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
R = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships'
HIDDEN = {'vanish', 'webHidden', 'specVanish'}
REVISION = {'ins', 'del', 'delText', 'moveFrom', 'moveTo', 'commentReference'}
OBJECT = {'drawing', 'pict', 'object', 'imagedata', 'blip', 'txbxContent', 'altChunk',
          'OLEObject', 'shape', 'sym', 'embeddedObj'}


def _audit_part(name, raw, titles):
    root = ET.fromstring(raw)
    tags = {_local(node.tag) for node in root.iter()}
    if tags & HIDDEN:
        raise _fail(name, '页眉页脚含隐藏文字，不能作为学生文件')
    if tags & REVISION:
        raise _fail(name, '页眉页脚含修订或批注标记，不能作为学生文件')
    if tags & OBJECT:
        raise _fail(name, '页眉页脚含图片、文本框、符号等未支持可显示对象')
    for position, paragraph in enumerate(root.iter(qn('p'))):
        _audit_paragraph(paragraph, name, position, titles)
    return {'paragraphs': len(list(root.iter(qn('p')))),
            'fingerprint': sha256(raw).hexdigest()}


def audit_header_footer_bytes(parts, titles, suffixes=()):
    """Audit every supplied header/footer part; unknown display content blocks the export."""
    allowed = _titles([*titles, *suffixes])
    audited = {}
    for name in sorted(parts):
        if not name.startswith(('word/header', 'word/footer')):
            continue
        audited[name] = _audit_part(name, parts[name], allowed)
    return {'parts': sorted(audited), 'titles': allowed}


def referenced_parts(index):
    """Only parts actually referenced by a section can render; resolve through document rels."""
    rels = index.get('relationships') or {}
    document = index['elements']['document']
    refs = document.xpath('.//w:sectPr/w:headerReference | .//w:sectPr/w:footerReference',
                          namespaces={'w': W})
    names = set()
    for reference in refs:
        kind = _local(reference.tag)
        relation = rels.get(reference.get('{%s}id' % R))
        if not relation:
            raise _fail('document', '页眉页脚引用缺少关系，不能作为学生文件')
        target = relation.get('target') or ''
        name = target if target.startswith('word/') else 'word/' + target.lstrip('/')
        if name not in index['package']['parts']:
            raise _fail(name, '页眉页脚引用目标缺失，不能作为学生文件')
        if not name.startswith('word/' + kind.replace('Reference', '')):
            raise _fail(name, '页眉页脚引用类型与部件不一致')
        names.add(name)
    return names


def audit_header_footer(source, index, titles):
    referenced = referenced_parts(index)
    with ZipFile(BytesIO(source)) as package:
        parts = {name: package.read(name) for name in referenced}
    result = audit_header_footer_bytes(parts, titles)
    return result
