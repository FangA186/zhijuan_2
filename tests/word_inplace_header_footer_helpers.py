"""Synthetic header/footer fixtures for the language-agnostic safety matrix."""
from io import BytesIO
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from docx import Document
from lxml import etree as ET
from services.draft_first.word_inplace.page_fields import _run, _total_field

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
REL = 'http://schemas.openxmlformats.org/package/2006/relationships'
FT = 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer'


def saved(document):
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def footer_paragraph(document, index=0):
    return document.sections[0].footer.paragraphs[index]


def add_footer_run(document, text, *, variant=None):
    section = document.sections[0]
    if variant == 'first':
        section.different_first_page_header_footer = True
        paragraph = section.first_page_footer.paragraphs[0]
    elif variant == 'even':
        document.settings.odd_and_even_pages_header_footer = True
        paragraph = section.even_page_footer.paragraphs[0]
    else:
        paragraph = footer_paragraph(document)
    paragraph.add_run(text)
    return document


def formula_footer(document, title='数学试题卷', columns=2, page_cached='4',
                   total_cached='8', cache_kind='text'):
    """The real WPS structure: { = { PAGE } *2 -1 } and { = { NUMPAGES } *2 }."""
    paragraph = footer_paragraph(document)
    runs = []
    for column in range(columns):
        if column:
            runs.append(_run(text='    '))
        runs.append(_run(text=title + ' 第'))
        cache = _run(instruction=page_cached) if cache_kind == 'instruction' else _run(text=page_cached)
        runs += [_run(kind='begin'), _run(instruction=' = '), _run(kind='begin'),
                 _run(instruction=' PAGE '), _run(kind='separate'), cache, _run(kind='end'),
                 _run(instruction=' *2 -1'), _run(kind='separate'), _run(text=page_cached),
                 _run(kind='end')]
        runs.append(_run(text=' 页 共'))
        runs += _total_field(total_cached, None)
        runs.append(_run(text=' 页'))
    for run in runs:
        paragraph._p.append(run)
    return document


def _rolling_zip(source, additions, transformations=()):
    with ZipFile(BytesIO(source)) as archive:
        parts = {name: archive.read(name) for name in archive.namelist() if not name.endswith('/')}
    for name, transform in transformations:
        parts[name] = transform(parts[name])
    parts.update(additions)
    buffer = BytesIO()
    with ZipFile(buffer, 'w', compression=ZIP_DEFLATED) as archive:
        for name in sorted(parts):
            info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = ZIP_DEFLATED
            archive.writestr(info, parts[name])
    return buffer.getvalue()


def footer_part(text):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<w:ftr xmlns:w="%s"><w:p><w:r><w:t xml:space="preserve">%s</w:t>'
            '</w:r></w:p></w:ftr>' % (W, text)).encode()


def add_unreferenced_footer(source, text='Answers: 1.A 2.B 3.C', name='word/footer9.xml',
                            rid='rId99'):
    def add_relationship(raw):
        root = ET.fromstring(raw)
        item = ET.SubElement(root, '{%s}Relationship' % REL)
        item.set('Id', rid)
        item.set('Type', FT)
        item.set('Target', name.split('/')[-1])
        return ET.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)

    return _rolling_zip(source, {name: footer_part(text)},
                        [('word/_rels/document.xml.rels', add_relationship)])


def replace_footer_bytes(source, payload):
    return _rolling_zip(source, {'word/footer1.xml': payload})


def tamper_output_footer(package_bytes, text='Answers: 1.A 2.B 3.C'):
    def transform(raw):
        root = ET.fromstring(raw)
        paragraph = ET.SubElement(root, '{%s}p' % W)
        run = ET.SubElement(paragraph, '{%s}r' % W)
        node = ET.SubElement(run, '{%s}t' % W)
        node.text = text
        return ET.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)

    return _rolling_zip(package_bytes, {}, [('word/footer1.xml', transform)])


def paragraph_text(part_bytes):
    return ''.join(node.text or '' for node in ET.fromstring(part_bytes).iter('{%s}t' % W))
