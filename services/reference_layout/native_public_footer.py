"""Rebuild proven dual-column footer frames using fresh public metadata only."""
import hashlib
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET
from .native_model import NS, q
from .native_package import xml_bytes
from .native_public_footer_source import footer_geometry

V = 'urn:schemas-microsoft-com:vml'
VERSION = 'native-public-footer-frames.v1'


def _text(paragraph, value, size=None):
    run = ET.SubElement(paragraph, q('r'))
    if size:
        ET.SubElement(ET.SubElement(run, q('rPr')), q('sz'), {q('val'): str(size)})
    ET.SubElement(run, q('t'), {'{http://www.w3.org/XML/1998/namespace}space': 'preserve'}).text = value


def _frame(paragraph, frame, index):
    wp='http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'
    wps='http://schemas.microsoft.com/office/word/2010/wordprocessingShape'
    a=NS['a']; x,y,width,height=frame['geometry']
    drawing=ET.SubElement(ET.SubElement(paragraph,q('r')),q('drawing'))
    anchor=ET.SubElement(drawing,'{'+wp+'}anchor',distT='0',distB='0',distL='114300',distR='114300',
        simplePos='0',relativeHeight=str(251_000_000+index),behindDoc='0',locked='0',layoutInCell='1',allowOverlap='1')
    ET.SubElement(anchor,'{'+wp+'}simplePos',x='0',y='0')
    for name,value,relative in [('positionH',x,'margin'),('positionV',y,'paragraph')]:
        position=ET.SubElement(anchor,'{'+wp+'}'+name,relativeFrom=relative)
        ET.SubElement(position,'{'+wp+'}posOffset').text=str(round(value*12700))
    extent={'cx':str(round(width*12700)),'cy':str(round(height*12700))}
    ET.SubElement(anchor,'{'+wp+'}extent',extent)
    ET.SubElement(anchor,'{'+wp+'}effectExtent',l='0',t='0',r='0',b='0')
    ET.SubElement(anchor,'{'+wp+'}wrapNone')
    ET.SubElement(anchor,'{'+wp+'}docPr',id=str(index),name=f'public-footer-{index}')
    ET.SubElement(anchor,'{'+wp+'}cNvGraphicFramePr')
    graphic=ET.SubElement(anchor,'{'+a+'}graphic')
    data=ET.SubElement(graphic,'{'+a+'}graphicData',uri=wps)
    shape=ET.SubElement(data,'{'+wps+'}wsp'); ET.SubElement(shape,'{'+wps+'}cNvSpPr',txBox='1')
    props=ET.SubElement(shape,'{'+wps+'}spPr'); transform=ET.SubElement(props,'{'+a+'}xfrm')
    ET.SubElement(transform,'{'+a+'}off',x='0',y='0');ET.SubElement(transform,'{'+a+'}ext',extent)
    ET.SubElement(ET.SubElement(props,'{'+a+'}prstGeom',prst='rect'),'{'+a+'}avLst')
    ET.SubElement(props,'{'+a+'}noFill');ET.SubElement(ET.SubElement(props,'{'+a+'}ln',w='6350'),'{'+a+'}noFill')
    content=ET.SubElement(ET.SubElement(shape,'{'+wps+'}txbx'),q('txbxContent'))
    node=ET.SubElement(content,q('p'));node.append(frame['properties']);_text(node,frame['text'])
    body=ET.SubElement(shape,'{'+wps+'}bodyPr',rot='0',spcFirstLastPara='0',vertOverflow='overflow',
        horzOverflow='overflow',vert='horz',wrap='square',lIns='0',tIns='0',rIns='0',bIns='0',numCol='1',
        spcCol='0',rtlCol='0',fromWordArt='0',anchor='t',anchorCtr='0',forceAA='0',compatLnSpc='1')
    ET.SubElement(body,'{'+a+'}spAutoFit')


def _footer(spec, title, left_margin, part_index):
    root = ET.Element(q('ftr'), nsmap={'w':NS['w'],'v':V})
    paragraph = ET.SubElement(root, q('p')); props = spec['properties']; paragraph.append(props)
    for node in list(props):
        if node.tag in {q('tabs'),q('ind')}: props.remove(node)
    ET.SubElement(props, q('ind'), {q('left'):'0',q('firstLine'):'0'})
    tabs = ET.SubElement(props, q('tabs'))
    for x,y in spec['title_origins']:
        ET.SubElement(tabs, q('tab'), {q('val'):'left',q('pos'):str(round((x-left_margin)*20))})
    for index,frame in enumerate(spec['frames']): _frame(paragraph,frame,10000+part_index*10+index)
    # Preserve source two-title baselines and mixed 10.5/12pt tail without retaining its prose.
    for _ in range(2):
        ET.SubElement(ET.SubElement(paragraph,q('r')),q('tab'))
        _text(paragraph,title[:-4],21)
        _text(paragraph,title[-4:],24)
    return root


def restore_public_footer_frames(source, candidate, title, *, converter):
    if not isinstance(title,str) or not 1 <= len(title) <= 180 or any(ord(c)<32 for c in title):
        raise ValueError('NATIVE_FOOTER_PUBLIC_TITLE_INVALID')
    specs = footer_geometry(source,converter)
    report = {'version':VERSION,'source_sha256':hashlib.sha256(source).hexdigest(),
        'public_title_sha256':hashlib.sha256(title.encode()).hexdigest(),'items':[]}
    if not specs: return candidate,{**report,'status':'NO_DUAL_SOURCE_FOOTER'}
    with ZipFile(BytesIO(source)) as archive:
        body = ET.fromstring(archive.read('word/document.xml'))
        margins = {int(n.get(q('left'))) for n in body.findall('.//w:sectPr/w:pgMar',NS)}
    if len(margins)!=1: raise ValueError('NATIVE_FOOTER_MARGIN_UNSUPPORTED')
    margin = margins.pop()/20
    with ZipFile(BytesIO(candidate)) as archive:
        files = {name:archive.read(name) for name in archive.namelist()}
    for part_index,(part,spec) in enumerate(specs.items()):
        if part not in files: raise ValueError('NATIVE_FOOTER_PART_BINDING_CHANGED')
        files[part] = xml_bytes(_footer(spec,title,margin,part_index))
        report['items'].append({'part':part,'logical_page_labels':[f['page'] for f in spec['frames'] if f['page']],
            'total':next(f['total'] for f in spec['frames'] if f['page']),
            'frame_geometry_pt':[f['geometry'] for f in spec['frames']],
            'title_origins_pt':spec['title_origins'],'left_margin_pt':margin,
            'visible_frame_lefts':[f['geometry'][0]+margin for f in spec['frames'] if f['page']],
            'source_prose_retained':False})
    output = BytesIO()
    with ZipFile(output,'w',ZIP_DEFLATED) as archive:
        for name,data in files.items(): archive.writestr(name,data)
    return output.getvalue(),{**report,'status':'APPLIED','page_label_semantics':'frozen_source_logical_dual_column_pages'}


def verify_public_footer_pdf(pdf, report, title):
    """Require both new titles and source logical labels inside their proven footer spans."""
    if report.get('status') != 'APPLIED': return
    import re
    import pypdfium2 as pdfium
    document = pdfium.PdfDocument(pdf)
    checked = []
    try:
        for number,page in enumerate(document,1):
            text = page.get_textpage(); chars=[]
            try:
                for index in range(text.count_chars()):
                    value=text.get_text_range(index,1); box=text.get_charbox(index)
                    if value.strip() and 0 <= box[1] and box[3] < 85: chars.append((value,box))
            finally: text.close()
            content=''.join(value for value,_ in chars)
            labels=[(int(a),int(b)) for a,b in re.findall(r'第(\d+)页共(\d+)页',content)]
            spec=next((item for item in report['items'] if sorted(a for a,b in labels)==sorted(item['logical_page_labels'])
                and all(b==item['total'] for a,b in labels)),None)
            if spec is None: raise ValueError('NATIVE_FOOTER_LOGICAL_LABELS_MISSING')
            target=''.join(title.split()); starts=[match.start() for match in re.finditer(re.escape(target),content)]
            if len(starts)!=2: raise ValueError('NATIVE_FOOTER_PUBLIC_TITLE_MISSING')
            boxes=[]
            for start in starts:
                members=[box for _,box in chars[start:start+len(target)]]
                boxes.append((min(b[0] for b in members),min(b[1] for b in members),max(b[2] for b in members),max(b[3] for b in members)))
            boxes.sort()
            label_lefts=sorted(spec['visible_frame_lefts'])
            for box,origin,label_left in zip(boxes,spec['title_origins_pt'],label_lefts,strict=True):
                if abs(box[0]-origin[0])>2 or box[2] > label_left-1:
                    raise ValueError('NATIVE_FOOTER_TITLE_CAPACITY_OR_POSITION')
            checked.append({'physical_page':number,'titles':2,'logical_labels':[a for a,b in labels]})
            page.close()
    finally: document.close()
    report['pdf_verification']={'status':'PASS','pages':checked}
