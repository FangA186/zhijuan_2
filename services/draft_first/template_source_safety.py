"""Reject active or external Word inputs before any semantic model or renderer call."""
from io import BytesIO
from pathlib import PurePosixPath
from zipfile import ZIP_DEFLATED, ZipFile
from lxml import etree as ET

CONTENT_TYPES = '[Content_Types].xml'
CONTENT_TYPE_NS = 'http://schemas.openxmlformats.org/package/2006/content-types'
MACRO_DOCUMENT = 'application/vnd.ms-word.document.macroEnabled.main+xml'
WORD_DOCUMENT = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml'


def validate_source_package(source):
    with ZipFile(BytesIO(source)) as package:
        _validate_package(package)


def _validate_package(package):
    entries = package.infolist()
    if sum(e.file_size for e in entries) > 80 * 1024 * 1024:
        raise ValueError('原Word解压容量超过安全限制')
    names = {entry.filename for entry in entries}
    if len(names) != len(entries):
        raise ValueError('原Word包含重名部件')
    content_types = None
    for entry in entries:
        name = entry.filename
        path = PurePosixPath(name)
        if path.is_absolute() or '..' in path.parts:
            raise ValueError('原Word包含非法路径')
        if 'vbaproject' in name.lower() or name.lower().endswith('vbadata.xml'):
            raise ValueError('原Word包含宏，不能用于学生模板')
        if not name.endswith(('.rels', '.xml')):
            continue
        root = ET.fromstring(package.read(entry), ET.XMLParser(
            resolve_entities=False, no_network=True, load_dtd=False))
        if root.getroottree().docinfo.doctype:
            raise ValueError('原Word包含XML实体声明，不能解析')
        if name == CONTENT_TYPES:
            content_types = root
            if any((item.get('ContentType') or '').lower().startswith(
                    ('application/vnd.ms-office.vba', 'application/vnd.ms-office.activex')) for item in root):
                raise ValueError('原Word包含宏或活动控件部件')
        if name.endswith('.rels'):
            if any(r.get('Type', '').rsplit('/', 1)[-1] in {'vbaProject', 'vbaData', 'control'} for r in root):
                raise ValueError('原Word包含宏或活动控件关系')
            if any(r.get('TargetMode') == 'External' for r in root):
                raise ValueError('原Word包含外部关系，需先移除链接或嵌入依赖')
    return content_types


def normalize_source_docx(source):
    """Validate before changing a macro-free package's main document declaration."""
    with ZipFile(BytesIO(source)) as package:
        types = _validate_package(package)
        if types is None:
            return source
        declarations = [item for item in types if item.tag == f'{{{CONTENT_TYPE_NS}}}Override'
                        and item.get('PartName') == '/word/document.xml']
        if len(declarations) > 1:
            raise ValueError('原Word主文档类型存在重复声明')
        if not declarations or declarations[0].get('ContentType') != MACRO_DOCUMENT:
            return source
        declarations[0].set('ContentType', WORD_DOCUMENT)
        normalized_types = ET.tostring(types, encoding='UTF-8', xml_declaration=True)
        buffer = BytesIO()
        with ZipFile(buffer, 'w', compression=ZIP_DEFLATED) as output:
            for entry in package.infolist():
                raw = normalized_types if entry.filename == CONTENT_TYPES else package.read(entry)
                output.writestr(entry, raw)
        return buffer.getvalue()


def open_source_docx(source):
    from docx import Document
    return Document(BytesIO(normalize_source_docx(source)))


def validate_frame_objects(block):
    unsupported = block.xpath('.//*[local-name()="textpath" or local-name()="object" or local-name()="altChunk" or local-name()="dataBinding"]')
    drawing_text = [node for node in block.iter() if node.tag == '{http://schemas.openxmlformats.org/drawingml/2006/main}t']
    if unsupported or drawing_text:
        raise ValueError('固定框架包含未分类艺术字、嵌入对象或数据绑定')
