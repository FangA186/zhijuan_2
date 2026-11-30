"""Place verified PNGs as page-anchored images, independent of text baselines."""
from io import BytesIO
from docx.shared import Pt
from lxml import etree as ET
from services.reference_layout.native_model import NS,q

WP='http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'


def anchored_image(document,box,raw,index,*,behind_text=False):
    p=document.add_paragraph();p.paragraph_format.space_before=p.paragraph_format.space_after=Pt(0)
    p.paragraph_format.line_spacing=Pt(1)
    run=p.add_run();run.font.size=Pt(1)
    run.add_picture(BytesIO(raw),width=Pt(box['width']),height=Pt(box['height']))
    drawing=run._r.find(q('drawing'));inline=drawing.find('{'+WP+'}inline')
    anchor=ET.Element('{'+WP+'}anchor',distT='0',distB='0',distL='0',distR='0',simplePos='0',
        relativeHeight=str(index+1),behindDoc='1' if behind_text else '0',locked='0',layoutInCell='1',allowOverlap='1' if behind_text else '0')
    ET.SubElement(anchor,'{'+WP+'}simplePos',x='0',y='0')
    for axis,value in [('H',box['x']),('V',box['y'])]:
        pos=ET.SubElement(anchor,'{'+WP+'}position'+axis,relativeFrom='page')
        ET.SubElement(pos,'{'+WP+'}posOffset').text=str(round(value*12700))
    extent=inline.find('{'+WP+'}extent');anchor.append(extent)
    ET.SubElement(anchor,'{'+WP+'}effectExtent',l='0',t='0',r='0',b='0')
    ET.SubElement(anchor,'{'+WP+'}wrapNone')
    for name in ['docPr','cNvGraphicFramePr']:
        node=inline.find('{'+WP+'}'+name)
        if node is not None:anchor.append(node)
    anchor.append(inline.find('{'+NS['a']+'}graphic'))
    drawing.remove(inline);drawing.append(anchor)


def verify_image_positions(pdf,assets,pages):
    import pypdfium2 as pdfium
    failures=[];verified=[]
    with pdfium.PdfDocument(pdf) as document:
        if len(document)!=len(pages):return [{'code':'PDF_COMPONENT_IMAGE_PAGE_COUNT'}],[]
        for page_meta,page in zip(pages,document,strict=True):
            expected=[a for a in assets if a['page']==page_meta['page']];actual=[];height=page.get_height()
            for image in page.get_objects():
                if image.type!=3:continue
                left,bottom,right,top=image.get_bounds();actual.append((left,height-top,right-left,top-bottom))
            if len(actual)!=len(expected):
                failures.append({'code':'PDF_COMPONENT_IMAGE_COUNT','page':page_meta['page']});continue
            used=set()
            for item in expected:
                wanted=[item['bbox'][k] for k in ('x','y','width','height')]
                matches=[i for i,b in enumerate(actual) if max(abs(a-c) for a,c in zip(wanted,b,strict=True))<=.2]
                if len(matches)!=1 or matches[0] in used:failures.append({'code':'PDF_COMPONENT_IMAGE_FRAME_CHANGED','component':item['id']});continue
                used.add(matches[0]);verified.append({'id':item['id'],'page':item['page'],'actual_bbox':actual[matches[0]]})
    return failures,verified
