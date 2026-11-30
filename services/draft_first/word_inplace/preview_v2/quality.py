"""Mechanical checks for the template-preserving preview output."""
from io import BytesIO
from zipfile import ZipFile

from lxml import etree as ET
from docx.oxml.ns import qn

from ..inventory import canon


class PreviewQualityError(ValueError):
    """The preview lost required template structure or current content."""


def assert_preview(source, document, content, spec, evidence, header_before, frame_tables,
                   grid_bound=None, *, scoring=None, preserved_images=0):
    from services.draft_first.word_quality import assert_word_output
    assert_word_output(source, document, content, grid_bound, scoring=scoring,
                       preserved_images=preserved_images)
    with ZipFile(BytesIO(document)) as package:
        root = ET.fromstring(package.read('word/document.xml'))
    title = content.get('title') or ''
    header = _header_text(root)
    if title and title not in header:
        raise PreviewQualityError('预览卷头未更新为当前卷名')
    if evidence.get('grade') and evidence['grade'] not in header:
        raise PreviewQualityError('预览卷头未更新为当前年级')
    if evidence.get('subject') and evidence['subject'] not in header:
        raise PreviewQualityError('预览卷头未更新为当前学科')
    if evidence.get('unit_cell') and evidence.get('unit') and evidence['unit'] not in header:
        raise PreviewQualityError('预览评分表未更新当前单元')
    old_title = evidence.get('source_title') or ''
    if len(old_title) > 6 and old_title not in title and old_title in header:
        raise PreviewQualityError('预览卷头仍保留旧卷信息')
    tables = [table_signature(table) for table in root.iter(qn('w:tbl'))]
    missing = [signature for signature in frame_tables if signature not in tables]
    if missing:
        raise PreviewQualityError('原模板卷尾表格或作文格缺失')
    return {'title': title, 'unit': evidence.get('unit'), 'frame_tables': len(frame_tables),
            'tables': len(tables), 'writing_grid_bound': sorted((grid_bound or {}).keys())}


def table_signature(table):
    """Rows, columns and visible text of a kept table; bookmarks do not change identity."""
    rows = len(list(table.iter(qn('w:tr'))))
    columns = len(list(table.iter(qn('w:gridCol'))))
    text = ''.join(node.text or '' for node in table.iter(qn('w:t')))
    return (rows, columns, text)


def _header_text(root):
    parts = []
    body = root.find(qn('w:body'))
    for child in list(body)[:12]:
        if child.tag == qn('w:p'):
            parts.append(''.join(node.text or '' for node in child.iter(qn('w:t'))))
        elif child.tag == qn('w:tbl'):
            parts.extend(node.text or '' for node in child.iter(qn('w:t')))
    return '\n'.join(parts)
