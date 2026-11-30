"""Infer source font sizes from original text widths measured in the actual converter.

This runs before authoring. It never fits or shrinks generated question text.
"""
from io import BytesIO
import statistics,math
import pypdfium2 as pdfium
from docx import Document
from docx.enum.section import WD_SECTION
from docx.shared import Pt
from services.workbench.reference_layout_docx import paragraph
from services.template_documents.source_conversion import docx_to_pdf


def calibrate_source_fonts(record,*,converter=docx_to_pdf):
    samples=[]
    for page in record['layout']['pages']:
        for e in page['elements']:
            if e.get('type')!='text' or not e.get('text','').strip():continue
            if '扫描全能王' in e['text'] or '扫描App' in e['text']:continue
            for bold in [False,True]:samples.append({'source_id':e['id'],'source_page':page['page'],'source_width':e['bbox']['width'],
                'source_height':e['bbox']['height'],'text':e['text'],'bold':bold})
    document=Document();per_page=60
    for index,item in enumerate(samples):
        if index%per_page==0:
            section=document.sections[0] if index==0 else document.add_section(WD_SECTION.NEW_PAGE)
            section.page_width=Pt(1000);section.page_height=Pt(1400)
            section.left_margin=section.right_margin=section.top_margin=section.bottom_margin=Pt(0)
            section.header_distance=section.footer_distance=Pt(0)
        item['calibration_page']=index//per_page;item['y']=20+(index%per_page)*22
        paragraph(document,{'x':10,'y':item['y'],'width':970,'height':20},item['text'],
            {'font_family':'宋体','font_size_pt':12,'line_height_pt':16,'bold':item['bold'],'auto_script_spacing':False})
    raw=BytesIO();document.save(raw);pdf=converter(raw.getvalue());result=[]
    with pdfium.PdfDocument(pdf) as rendered:
        if len(rendered)!=math.ceil(len(samples)/per_page):raise ValueError('PDF_FONT_CALIBRATION_PAGE_COUNT')
        for page_index,page in enumerate(rendered):
            text=page.get_textpage();glyphs=[];height=page.get_height()
            try:
                for i in range(text.count_chars()):
                    char=text.get_text_range(i,1)
                    if not char.strip():continue
                    x0,y0,x1,y1=text.get_charbox(i);glyphs.append((char,(x0,height-y1,x1,height-y0)))
            finally:text.close()
            for item in [s for s in samples if s['calibration_page']==page_index]:
                chars=[(c,b) for c,b in glyphs if item['y']<=((b[1]+b[3])/2)<item['y']+20]
                if ''.join(c for c,_ in chars)!=''.join(item['text'].split()):raise ValueError('PDF_FONT_CALIBRATION_TEXT_CHANGED')
                width=max(b[2] for _,b in chars)-min(b[0] for _,b in chars)
                inferred=round(item['source_width']/width*12*2)/2
                if not 6<=inferred<=36:raise ValueError('PDF_FONT_CALIBRATION_UNSUPPORTED_SIZE')
                result.append({'source_id':item['source_id'],'source_page':item['source_page'],'bold':item['bold'],
                    'source_ink_width_pt':item['source_width'],'reference_ink_width_at_12pt':width,
                    'reference_ink_offset_at_12pt':[min(b[0] for _,b in chars)-10,min(b[1] for _,b in chars)-item['y']],
                    'inferred_font_size_pt':inferred,'method':'original_text_actual_converter_width.v1'})
    return result
