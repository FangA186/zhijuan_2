"""Mechanical template-output gates; visual/WPS review remains separate evidence."""
from io import BytesIO
from zipfile import ZipFile
import re
import unicodedata
from lxml import etree as ET
from pypdf import PdfReader
from services.reference_layout.fidelity_policy import page_count_allowed
from .text_tables import text_blocks
from .template_answer_space import RULE


def normalized(text):
    return re.sub(r'[\s_＿]+', '', unicodedata.normalize('NFKC',text))


def fragments(node):
    text=node.get('text') or ''
    if node['kind']=='answer_space':
        from .blank_space_contract import blank_space_rows
        if blank_space_rows(node) is not None:
            return []
        return [line for line in text.splitlines() if not RULE.fullmatch(line)]
    result=[]
    for kind, value in text_blocks(text):
        if kind=='text':result.append(value)
        else:result.extend(cell for row in value for cell in row)
    return result


def scored_stems(root, scoring):
    """Find the numbered question paragraphs used to place visible score labels."""
    from docx.oxml.ns import qn
    from .docx_helpers import node_bookmark, score_labels

    labels = {node_bookmark(key): (key, label) for key, label in score_labels(scoring).items()}
    stems = {}
    for mark in root.iter(qn('w:bookmarkStart')):
        entry = labels.get(mark.get(qn('w:name')))
        if entry:
            paragraph = mark.getparent()
            text = ''.join(run.text or '' for run in paragraph.iter(qn('w:t')))
            node_id, label = entry
            stems[node_id] = (normalized(text), label)
    return stems


def expected_fragments(node, stems):
    """Reconstruct scored question text at its first line; keep the continuation contiguous."""
    scored = stems.get(node['node_id'])
    if scored and node['kind'] == 'question' and node.get('text', '').strip():
        from .score_placement import number_prefix
        paragraph, label = scored
        prefix = normalized(number_prefix(node.get('number_label'), 'question'))
        first, newline, rest = node['text'].lstrip().partition('\n')
        if prefix and paragraph.startswith(prefix) and re.match(r'^\(\d+(?:\.\d+)?分\)', paragraph[len(prefix):]):
            node = {**node, 'text': label + first + newline + rest}
        elif paragraph.startswith(prefix + normalized(first)):
            node = {**node, 'text': first + label + newline + rest}
    return [value for part in fragments(node) if (value := normalized(part))]


def pdf_body_text(data, count, root=None, *, filter_numbered_footer=False):
    from .pdf_reading_order import body_text
    return body_text(data, count, normalized, root, filter_numbered_footer=filter_numbered_footer)


def geometry_signature(docx):
    # Compare actual geometry attributes, not inherited xmlns declarations removed
    # by safe-package cleanup. Prefix/namespace serialization is not page geometry.
    with ZipFile(BytesIO(docx)) as package:
        root=ET.fromstring(package.read('word/document.xml'))
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    def signature(node):
        return None if node is None else (node.tag,tuple(sorted(node.attrib.items())),tuple(signature(c) for c in node))
    return [tuple(signature(section.find('w:'+tag,ns)) for tag in ('pgSz','cols','pgMar','type'))
            for section in root.findall('.//w:sectPr',ns)]


def check_template_output(source, output, content, source_pdf, output_pdf, *, reference_mode='questions',
                          validated_word=False, scoring=None):
    if reference_mode not in {'questions', 'layout_only'}:
        raise ValueError('参考卷用途无效，不能确定分页检查依据')
    with ZipFile(BytesIO(output)) as package:
        root=ET.fromstring(package.read('word/document.xml'))
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
        'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
    xml_text=normalized(''.join(root.xpath('//w:t/text()',namespaces=ns)))
    pdf = PdfReader(BytesIO(output_pdf))
    extraction_error = None
    try:
        pdf_text = pdf_body_text(output_pdf, len(pdf.pages), root, filter_numbered_footer=validated_word)
    except ValueError as exc:
        pdf_text, extraction_error = '', str(exc)
    streams = [pdf_text]
    if validated_word and extraction_error is None:
        from .pdf_reading_order import stream_body_text
        streams.append(stream_body_text(pdf, normalized, root))
    missing_xml=[];missing_pdf=[]
    if normalized(content['title']) not in xml_text:
        missing_xml.append('$title')
    if all(normalized(content['title']) not in stream for stream in streams):
        missing_pdf.append('$title')
    stems = scored_stems(root, scoring)
    for node in content['nodes']:
        expected = expected_fragments(node, stems)
        if any(value not in xml_text for value in expected):missing_xml.append(node['node_id'])
        if any(all(value not in stream for stream in streams) for value in expected):
            missing_pdf.append(node['node_id'])
    source_pages=len(PdfReader(BytesIO(source_pdf)).pages)
    images=sum(n['kind']=='image' and n.get('asset') is not None for n in content['nodes'])
    image_count=len(root.findall('.//a:blip',ns))
    geometry=geometry_signature(source)==geometry_signature(output)
    page_ok = (source_pages > 0 and len(pdf.pages) > 0 if reference_mode == 'layout_only'
               else page_count_allowed(source_pages, len(pdf.pages), 'major_layout_v1'))
    warnings = ([f'当前为版式参考，题量可变化；服务器 PDF 新卷共{len(pdf.pages)}页。Word页数以所用软件实际排版为准。']
                if reference_mode == 'layout_only' else [])
    from .docx_helpers import node_bookmark
    expected_bookmarks = {node_bookmark(n['node_id']) for n in content['nodes']}
    bookmarks = root.xpath('//w:bookmarkStart/@w:name',namespaces=ns)
    issues = [extraction_error] if extraction_error else []
    if not validated_word:
        from .blank_space_contract import assert_blank_spaces
        try:
            assert_blank_spaces(root, content)
        except ValueError as exc:
            issues.append(str(exc))
        from .legacy_response_validation import validate_authored_answer_spaces
        try:
            validate_authored_answer_spaces(content, allow_empty_default=True)
        except ValueError as exc:
            issues.append(str(exc))
    if set(bookmarks) != expected_bookmarks or len(bookmarks) != len(expected_bookmarks):
        issues.append('Word公开节点书签不完整或重复')
    if missing_xml:issues.append('Word内容缺失：'+','.join(missing_xml))
    if missing_pdf:issues.append('PDF可见文字未完整保留：'+','.join(missing_pdf))
    if images!=image_count:issues.append('题意图片数量不匹配')
    if root.xpath('//w:p[.//a:blip]/w:pPr/w:spacing[@w:lineRule="exact"]',namespaces=ns):
        issues.append('图片段落使用固定行距，存在裁图风险')
    if not geometry:issues.append('纸张或分栏改变')
    if not page_ok:issues.append(f'PDF分页超出主要版式范围：参考卷{source_pages}页，新卷{len(pdf.pages)}页')
    return {'status':'FAIL' if issues else 'PASS','issues':issues,'source_pages':source_pages,
            'output_pages':len(pdf.pages),'page_count_format':'pdf','reference_mode':reference_mode,
            'warnings':warnings,'expected_images':images,'output_images':image_count,
            'missing_word_nodes':missing_xml,'missing_pdf_nodes':missing_pdf,'geometry_preserved':geometry,
            'fidelity_policy':'major_layout_v1','visual_review':'REQUIRED','wps_review':'REQUIRED'}


def source_reference_pdf(source):
    from .template_fonts import apply_font_profile
    from .docx_helpers import pdf_from_docx
    from .template_source_safety import normalize_source_docx
    return pdf_from_docx(apply_font_profile(normalize_source_docx(source)))
