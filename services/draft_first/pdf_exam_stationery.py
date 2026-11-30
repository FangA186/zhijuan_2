"""Reviewed non-question regions of a specific scanned, blank exam form.

Crop coordinates are in a 1000-unit-wide view of each sheet. These rectangles
must never be used on a different PDF, even one with the same title.
"""
from hashlib import sha256
from io import BytesIO

from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
import pypdfium2 as pdfium

SOURCE_SHA = '5b0525f987b2966768b5d826fdf94e292270bc711442aacb281763ad7c9ebfdb'
PANELS = [(0,(25,124,110,655)), (1,(890,44,975,575)), (2,(88,40,176,572)), (3,(827,123,911,655))]


def _panels(spec):
    from services.template_documents.repository import TemplateDocumentRepository
    from services.template_search.storage import TemplateFileStore
    from services.workbench.upload_source_purposes import primary_original_assets
    from .pdf_major_layout import _pdf_lock
    source = spec['layout_preferences']['layout_profile']['source']
    assets = primary_original_assets(TemplateDocumentRepository().get_source_bundle(source['template_id']))
    if len(assets)!=1 or assets[0]['sha256']!=SOURCE_SHA or source['sha256']!=SOURCE_SHA:
        raise ValueError('PDF 页边栏与核对过的原件不一致')
    raw = TemplateFileStore().read(assets[0]['storage_key'])
    if sha256(raw).hexdigest()!=SOURCE_SHA:
        raise ValueError('PDF 页边栏原件已变化')
    images = []
    with _pdf_lock, pdfium.PdfDocument(raw) as doc:
        for index,(x,y,right,bottom) in PANELS:
            page = doc[index]
            bitmap = page.render(scale=2500/page.get_width())
            try:
                cropped = bitmap.to_pil().crop(tuple(round(n*2.5) for n in (x,y,right,bottom)))
                image = BytesIO()
                cropped.save(image,'PNG')
                images.append(image.getvalue())
            finally:
                bitmap.close()
                page.close()
    return images


# Bounding rectangles of the printed body (not the entire scanned sheet), in
# the same coordinate system as the crops. The logical pages have equal widths.
FRAMES = [(138,126,880,656), (116,46,862,576), (203,42,949,572), (52,126,798,656)]


def style_exam(document):
    style = document.styles['Normal']
    style.font.size = Pt(10.5)
    style.paragraph_format.space_before = Pt(0)
    style.paragraph_format.space_after = Pt(0)
    style.paragraph_format.line_spacing = Pt(16)


def finish_sheet(section,index,count,title,image):
    from .pdf_layout_header import anchor_picture
    from docx.enum.section import WD_SECTION
    section.start_type = WD_SECTION.NEW_PAGE
    slot = index if index<4 else (2 if index%2==0 else 3)
    left,top,right,bottom = FRAMES[slot]
    scale = section.page_width.pt/1000
    section.left_margin,section.right_margin = Pt(left*scale),Pt((1000-right)*scale)
    section.top_margin,section.bottom_margin = Pt(top*scale),Pt(section.page_height.pt-bottom*scale)
    section.footer_distance = Pt(section.bottom_margin.pt-13)
    section.header.is_linked_to_previous = False
    for element in section._sectPr.xpath('./w:footerReference'):
        section._sectPr.remove(element)
    section.footer.is_linked_to_previous = False
    l,t,r,b = PANELS[slot][1]
    anchor_picture(section.header.paragraphs[0],BytesIO(image),l*scale,t*scale,(r-l)*scale,(b-t)*scale,'原卷印刷页边栏')
    p=section.footer.paragraphs[0]
    p.clear()
    p.paragraph_format.space_after=Pt(0)
    p.paragraph_format.line_spacing=Pt(1)
    width=section.page_width-section.left_margin-section.right_margin
    table=section.footer.add_table(rows=1,cols=2,width=width)
    table.autofit=False
    for col,cell in enumerate(table.rows[0].cells):
        cell.width=int(width/2)
        caption=cell.paragraphs[0]
        caption.alignment=WD_ALIGN_PARAGRAPH.CENTER
        caption.paragraph_format.line_spacing=Pt(10)
        caption.paragraph_format.space_after=Pt(0)
        run=caption.add_run(f'{title}　 第 {index*2+col+1} 页　共 {count*2} 页')
        run.font.size=Pt(7.5)


def exam_heading(document,spec,title):
    upper,subject = title.split('语文',1) if '语文' in title else (title,'')
    from .template_geometry import column_width_twips
    region = next((part for part in ('特别行政区','自治区','省','市') if part in upper), None)
    split = upper.index(region)+len(region) if region else 0
    left,right = upper[:split],upper[split:]
    mock = subject.startswith('模拟')
    if mock:
        subject = subject.removeprefix('模拟')
    table = document.add_table(rows=1,cols=2)
    table.autofit = False
    width = column_width_twips(document)/20
    for index,cell in enumerate(table.rows[0].cells):
        cell.width = table.columns[index].width = Pt(width*(.44 if index==0 else .56))
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = Pt(10)
        p.paragraph_format.space_after = Pt(8)
        p.paragraph_format.line_spacing = Pt(21)
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if index==0 else WD_ALIGN_PARAGRAPH.LEFT
        words = (left+'\n模拟考试' if mock else left) if index==0 else right
        p.add_run(words.strip()).font.size = Pt(15)
    heading=document.add_paragraph()
    heading.alignment=WD_ALIGN_PARAGRAPH.CENTER
    heading.paragraph_format.space_before=Pt(12)
    heading.paragraph_format.space_after=Pt(26)
    heading.paragraph_format.line_spacing=Pt(24)
    r=heading.add_run('语文试题卷' if subject in ('试卷','试题卷') else '语文'+subject if subject else title)
    r.bold=False
    r.font.size=Pt(17)
    r._r.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'),'HYZhongJianHeiJ')
    from .paper_delivery import PAPER_ANSWER_NOTICE, PAPER_ONLY, delivery_mode
    if delivery_mode(spec) == PAPER_ONLY:
        notices = ['考生须知：1. ' + PAPER_ANSWER_NOTICE, f"2. 考试时间 {spec['duration_minutes']} 分钟。"]
    else:
        notices = ['考生须知：1. 本试卷分为试题卷和答题卷两部分。',
                   f"2. 考试时间 {spec['duration_minutes']} 分钟。",
                   '3. 考生须在答题卷上作答，在试题卷、草稿纸上作答无效。']
    for line in notices:
        p=document.add_paragraph(line)
        p.paragraph_format.left_indent=Pt(52 if not line.startswith('考生') else 0)
        p.paragraph_format.space_after=Pt(0)
    p.paragraph_format.space_after=Pt(10)
