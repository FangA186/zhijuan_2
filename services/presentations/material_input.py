"""Extract local presentation sources without dispatching an agent."""
from io import BytesIO
from pathlib import PurePosixPath
import posixpath
from zipfile import BadZipFile, ZipFile
from lxml import etree as ET
from services.template_documents.source_conversion import check_docx_package, legacy_to_docx, legacy_to_pptx
from services.upload_limits import MAX_FILE_BYTES
from .artifact import A, P, R, _xml

FORMATS = ('.pptx', '.ppt', '.docx', '.doc', '.pdf', '.txt')
W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'


def _office(data, ext):
    with ZipFile(BytesIO(data)) as z:
        entries = z.infolist()
        if (len(entries) > 5000 or len(set(z.namelist())) != len(entries)
                or sum(e.file_size for e in entries) > 256 * 1024**2):
            raise ValueError('Office 文件过大或包含重复部件')
        for e in entries:
            path = PurePosixPath(e.filename)
            if (path.is_absolute() or '..' in path.parts or '\\' in e.filename or e.flag_bits & 1
                    or e.file_size > MAX_FILE_BYTES or 'vbaproject' in e.filename.lower()
                    or 'oleobject' in e.filename.lower() or '/activex/' in e.filename.lower()):
                raise ValueError('请使用未加密且不含宏或嵌入程序的 Office 文档')
            if e.filename.endswith('.rels'):
                for rel in _xml(z, e.filename):
                    if rel.get('TargetMode') == 'External' and not (
                        rel.get('Type','').endswith('/hyperlink') and
                        rel.get('Target','').lower().startswith(('http://','https://','mailto:'))
                    ):
                        raise ValueError('文件引用了外部资源，请先嵌入后再上传')
        if ext == '.docx':
            check_docx_package(data)
            lines = [''.join(t.text or '' for t in p.iter(W+'t')) for p in _xml(z,'word/document.xml').iter(W+'p')]
            return '\n'.join(lines).strip(), None
        rels = {r.get('Id'):r for r in _xml(z,'ppt/_rels/presentation.xml.rels')}
        ids = _xml(z,'ppt/presentation.xml').findall(f'{P}sldIdLst/{P}sldId')
        if not ids:
            raise ValueError('PPT 中没有幻灯片')
        pages = []
        for i, item in enumerate(ids, 1):
            rel = rels[item.attrib[R+'id']]
            target = posixpath.normpath(posixpath.join('ppt',rel.attrib['Target'])).lstrip('/')
            if not target.startswith('ppt/slides/') or not rel.get('Type','').endswith('/slide'):
                raise ValueError('PPT 页面关系无效')
            slide = _xml(z,target)
            lines = [''.join(t.text or '' for t in p.iter(A+'t')) for p in slide.iter(A+'p')]
            if any(t.strip() for t in lines):
                pages.append(f'第 {i} 页\n'+'\n'.join(lines))
        return '\n\n'.join(pages), len(ids)


def _text(raw):
    encodings = ('utf-16',) if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else ('utf-8-sig','gb18030')
    for encoding in encodings:
        try:
            text = raw.decode(encoding)
        except UnicodeDecodeError:
            continue
        if any(ord(c)<32 and c not in '\r\n\t\f' for c in text):
            break
        return text.strip()
    raise ValueError('TXT 编码无法识别，请另存为 UTF-8 文本')


def prepare(raw, ext):
    if ext in ('.doc', '.ppt') and raw.startswith(b'PK\x03\x04'):
        ext += 'x'  # Some Office downloads keep a legacy suffix on an OOXML package.
    if ext == '.doc' and raw.startswith(b'{\\rtf'):
        raw, ext = legacy_to_docx(raw, extension='.rtf'), '.docx'
    if ext in ('.doc','.ppt'):
        if not raw.startswith(bytes.fromhex('d0cf11e0a1b11ae1')):
            raise ValueError('旧版 Office 文件格式与扩展名不符，请另存为 DOCX 或 PPTX')
        raw = legacy_to_docx(raw) if ext == '.doc' else legacy_to_pptx(raw)
        ext += 'x'
    count = None
    if ext in ('.pptx','.docx'):
        try:
            text, count = _office(raw,ext)
        except (BadZipFile, KeyError, RuntimeError, ET.XMLSyntaxError, SyntaxError, OSError) as exc:
            raise ValueError('Office 文件损坏或格式不符，请重新导出') from exc
    elif ext == '.pdf':
        from .material_pdf import extract
        text = extract(raw)
    elif ext == '.txt':
        text = _text(raw)
    else:
        raise ValueError('支持 PPT、PPTX、DOC、DOCX、PDF 或 TXT')
    if not text.strip() and ext != '.pptx':
        raise ValueError('没有提取到可用正文，请提供含文字的文件')
    if len(text.encode('utf-8')) > 4 * 1024**2:
        raise ValueError('提取的文字超过 4MB，请拆分材料')
    return raw, ext, text, count
