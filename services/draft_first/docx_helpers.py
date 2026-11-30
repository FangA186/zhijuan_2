"""DOCX layout, stable bookmarks and asset integrity for draft-first artifacts."""
from hashlib import sha1, sha256
from io import BytesIO
from docx import Document
from docx.enum.section import WD_ORIENT, WD_SECTION
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor
from .validation import node_map

DOCX_MEDIA = 'application/vnd.openxmlformats-officedocument.wordprocessingml.document'


def node_bookmark(node_id):
    return 'draft_' + sha1(node_id.encode()).hexdigest()[:20]


def children(document, parent_id):
    return sorted((n for n in document['nodes'] if n['parent_id'] == parent_id),
                  key=lambda n: (n['order'], n['node_id']))


def roots(document):
    return children(document, None)


def question_nodes(document):
    return [n for n in document['nodes'] if n['kind'] in {'question', 'subquestion'}]


def score_labels(scoring):
    result = {}
    for item in (scoring or {}).get('items', []):
        if item['kind'] not in {'question', 'independent', 'bonus'} or item['points_x100'] is None:
            continue
        if item['status'] != 'KNOWN':
            continue
        for owner in item['owner_node_ids']:
            result[owner] = f"（{item['points_x100'] / 100:g}分）"
    return result


def _apply_layout_profile(section, prefs):
    """Apply reference-major geometry; unknown/null geometry is left to Word defaults."""
    profile = (prefs or {}).get('layout_profile')
    if not isinstance(profile, dict):
        return
    sections = profile.get('sections') or []
    first = sections[0] if sections else {}
    size_mm = first.get('page_size_mm')
    if isinstance(size_mm, dict) and size_mm.get('width') and size_mm.get('height'):
        section.page_width = Cm(size_mm['width'] / 10.0)
        section.page_height = Cm(size_mm['height'] / 10.0)
    if first.get('orientation') == 'landscape':
        section.orientation = WD_ORIENT.LANDSCAPE
    margins = first.get('margins_pt')
    if isinstance(margins, dict):
        for attr in ('top', 'right', 'bottom', 'left'):
            value = margins.get(attr)
            if isinstance(value, (int, float)):
                setattr(section, attr + '_margin', Pt(value))
    columns = first.get('native_columns')
    if isinstance(columns, int) and columns >= 2:
        cols = section._sectPr.xpath('./w:cols')[0]
        cols.set(qn('w:num'), str(columns))
        spacing = first.get('column_spacing_pt')
        if isinstance(spacing, (int, float)):
            cols.set(qn('w:space'), str(int(round(spacing * 20))))


def new_document(spec, title, subtitle):
    document = Document()
    from .standard_typography import english_document
    document._draft_english = english_document(spec, title)
    section = document.sections[0]
    prefs = spec.get('layout_preferences') or {}
    _apply_layout_profile(section, prefs)
    if not (prefs.get('layout_profile') or {}).get('sections'):
        paper = prefs.get('paper_size', 'A4')
        section.page_width, section.page_height = (Cm(29.7), Cm(42)) if paper == 'A3' else (Cm(21), Cm(29.7))
        section.top_margin = section.bottom_margin = Cm(1.8)
        section.left_margin = section.right_margin = Cm(1.8)
        columns = prefs.get('columns', 1)
        if columns == 2:
            cols = section._sectPr.xpath('./w:cols')[0]
            cols.set(qn('w:num'), '2')
            cols.set(qn('w:space'), '360')
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    footer.add_run('第 ')
    for instruction, suffix in [('PAGE', ' 页 / 共 '), ('NUMPAGES', ' 页')]:
        field = OxmlElement('w:fldSimple')
        field.set(qn('w:instr'), instruction)
        footer._p.append(field)
        footer.add_run(suffix)
    from .standard_typography import standard_typography
    if not prefs.get('typography'):
        standard_typography(document, prefs.get('body_east_asia', '宋体'))
    document.styles['Normal'].font.name = 'Times New Roman'
    document.styles['Normal'].font.size = Pt(11)
    typography = prefs.get('typography')
    if typography:
        from .source_typography import style_document, set_run_style
        style_document(document, typography)
        for run in footer.runs:
            set_run_style(run, typography['footer'])
    for name in ('Title', 'Heading 1', 'Heading 2'):
        style = document.styles[name]
        style.font.color.rgb = RGBColor(0, 0, 0)
        for border in style.element.xpath('./w:pPr/w:pBdr'):
            border.getparent().remove(border)
    if prefs.get('source') == 'reference_pdf_major_v1':
        from .pdf_layout_header import add_pdf_header
        add_pdf_header(document, spec, title)
        return document
    document.add_heading(title, 0)
    subtitle_paragraph = document.add_paragraph(subtitle)
    purpose = {'formal': '正式考试', 'review': '复习', 'practice': '练习', 'diagnosis': '诊断'}.get(spec.get('purpose'), '未定')
    metadata = document.add_paragraph(f"考试时长：{spec.get('duration_minutes', '未定')}分钟；用途：{purpose}")
    if typography:
        for paragraph in (subtitle_paragraph, metadata):
            for run in paragraph.runs:
                set_run_style(run, typography['metadata'])
    return document


def bookmarked_paragraph(document, node, text='', *, bold=False):
    paragraph = document.add_paragraph()
    start = OxmlElement('w:bookmarkStart')
    start.set(qn('w:id'), str(abs(int(sha1(node['node_id'].encode()).hexdigest()[:8], 16)) % 2000000000))
    start.set(qn('w:name'), node_bookmark(node['node_id']))
    end = OxmlElement('w:bookmarkEnd')
    end.set(qn('w:id'), start.get(qn('w:id')))
    paragraph._p.insert(0, start)
    paragraph._p.append(end)
    if text:
        from .text_tables import add_node_text
        add_node_text(document, paragraph, text, bold)
    return paragraph


def add_image(document, node, assets, store):
    from docx.shared import Inches
    asset = node['asset']
    if not asset or asset['asset_id'] not in assets:
        raise ValueError(f"图片 {node['node_id']} 缺少当前会话资产")
    expected = assets[asset['asset_id']]
    data = store.read(expected['storage_key'])
    if sha256(data).hexdigest() != asset['sha256']:
        raise ValueError(f"图片 {node['node_id']} 内容hash已变化")
    paragraph = bookmarked_paragraph(document, node)
    from .public_images import public_png
    from .template_geometry import column_width_twips
    data, image_width, image_height = public_png(data)
    section = document.sections[-1]
    max_height = (section.page_height - section.top_margin - section.bottom_margin) / 914400
    width = min(3.2, column_width_twips(document) / 1440, max_height * image_width / image_height)
    picture = paragraph.add_run().add_picture(BytesIO(data), width=Inches(width))
    picture._inline.docPr.set('descr', asset.get('alt_text') or '题目配图')
    paragraph.paragraph_format.line_spacing = 1.0
    caption = asset.get('alt_text') if not asset['asset_id'].startswith('diagram-') else None
    paragraph.paragraph_format.keep_with_next = bool(caption)
    if caption:
        document.add_paragraph('图注：' + asset['alt_text'])


def as_bytes(document):
    output = BytesIO()
    document.save(output)
    return output.getvalue()


def pdf_from_docx(data, *, font_warnings=None, preserve_word_layout=False):
    from services.template_documents.source_conversion import docx_to_pdf
    from .pdf_frame_spacing import pdf_frame_spacing
    source = data if preserve_word_layout else pdf_frame_spacing(data)
    result = docx_to_pdf(source, exact_fonts=False, font_warnings=font_warnings)
    if not result.startswith(b'%PDF-') or b'%%EOF' not in result[-2048:]:
        raise ValueError('PDF转换结果不完整')
    return result


def assert_docx(data):
    Document(BytesIO(data))
    return True


def answer_text_map(content):
    return {node_id: node['text'] for node_id, node in node_map(content).items()}
