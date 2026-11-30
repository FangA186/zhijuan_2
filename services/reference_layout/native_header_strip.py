"""Finite sealing-strip image proof; no question image can enter this header path."""
from functools import lru_cache
from io import BytesIO
import posixpath
from PIL import Image
from lxml import etree as ET
from .native_model import NS as BASE_NS
NS={**BASE_NS,'wp':'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'}

LABEL='密封线内不要答题'


def strip_glyph_image(raw):
    image=Image.open(BytesIO(raw)).convert('RGB');w,h=image.size
    if not 40<=w<=500 or not 500<=h<=4000 or not 5<=h/w<=20:
        raise ValueError('NATIVE_HEADER_STRIP_DIMENSIONS_INVALID')
    ink={(x,y) for y in range(h) for x in range(w) if min(image.getpixel((x,y)))<128}
    columns={x:sum((x,y) in ink for y in range(h)) for x in range(w)}
    line=[x for x,n in columns.items() if n>h*.3]
    if not line or line!=list(range(min(line),max(line)+1)) or len(line)>w*.04 or min(line)<w*.65:
        raise ValueError('NATIVE_HEADER_STRIP_LINE_UNPROVEN')
    remaining={(x,y) for x,y in ink if x not in line}
    if any(x>=min(line)-w*.05 for x,y in remaining):
        raise ValueError('NATIVE_HEADER_STRIP_EXTRA_INK')
    bands=[]
    for y in sorted({y for x,y in remaining}):
        if not bands or y>bands[-1][-1]+1:bands.append([y])
        else:bands[-1].append(y)
    if len(bands)!=len(LABEL):raise ValueError('NATIVE_HEADER_STRIP_GLYPH_COUNT')
    heights=[b[-1]-b[0]+1 for b in bands];gaps=[b[0]-a[-1]-1 for a,b in zip(bands,bands[1:])]
    if min(heights)<5 or max(heights)>1.2*min(heights) or min(gaps)<5 or max(gaps)>1.2*min(gaps):
        raise ValueError('NATIVE_HEADER_STRIP_GLYPH_LAYOUT')
    cell=max(heights)*3
    canvas=Image.new('RGB',(len(LABEL)*cell,cell+10),'white')
    for index,band in enumerate(bands):
        xs=[x for x,y in remaining if band[0]<=y<=band[-1]]
        crop=image.crop((min(xs)-2,band[0]-2,max(xs)+3,band[-1]+3))
        if not .7<=crop.width/crop.height<=1.3:raise ValueError('NATIVE_HEADER_STRIP_GLYPH_SHAPE')
        crop=crop.resize((crop.width*2,crop.height*2))
        canvas.paste(crop,(index*cell+5,5))
    out=BytesIO();canvas.save(out,'PNG');return out.getvalue()


@lru_cache(maxsize=16)
def prove_strip(raw):
    from .image_vision import _run
    result=_run(strip_glyph_image(raw),30,single_orientation=True)
    views=result.get('orientations',[])
    if len(views)!=1 or views[0].get('rotation')!=0:
        raise ValueError('NATIVE_HEADER_STRIP_RECOGNITION_FAILED')
    text=''.join(''.join(row.get('text','').split()) for row in views[0].get('text',[]))
    if text not in {LABEL,'密封线内不要答題'}:raise ValueError('NATIVE_HEADER_STRIP_TEXT_UNPROVEN')
    return True


def public_strip_header(root,package,part):
    if not package or not part:return None
    drawings=root.findall('.//w:drawing',NS)
    if len(drawings)!=1:return None
    allowed={'drawing','anchor','simplePos','positionH','positionV','posOffset','extent','effectExtent',
        'wrapNone','docPr','cNvGraphicFramePr','graphicFrameLocks','graphic','graphicData','pic',
        'nvPicPr','cNvPr','cNvPicPr','picLocks','blipFill','blip','stretch','fillRect','spPr',
        'xfrm','off','ext','prstGeom','avLst'}
    if any(ET.QName(n).localname not in allowed for n in drawings[0].iter()):return None
    attrs={'distT','distB','distL','distR','simplePos','relativeHeight','behindDoc','locked','layoutInCell',
        'allowOverlap','x','y','cx','cy','l','t','r','b','relativeFrom','id','name','descr','title',
        'noChangeAspect','uri','embed','prst'}
    for node in drawings[0].iter():
        if any(ET.QName(key).localname not in attrs for key in node.attrib):return None
        if any(key.startswith('{'+NS['r']+'}') and ET.QName(node).localname!='blip' for key in node.attrib):return None
    graphic=drawings[0].find('.//a:graphicData',NS)
    if graphic is None or graphic.get('uri')!='http://schemas.openxmlformats.org/drawingml/2006/picture':return None
    if root.xpath('.//w:t|.//w:instrText|.//w:object|.//w:altChunk',namespaces=NS):return None
    anchor=drawings[0].find('wp:anchor',NS)
    if anchor is None or len(drawings[0])!=1:return None
    for key in ('positionH','positionV'):
        node=anchor.find('wp:'+key,NS)
        if node is None or node.get('relativeFrom')!='page' or node.find('wp:posOffset',NS) is None:return None
        if not 0<=int(node.find('wp:posOffset',NS).text)/12700<=2000:return None
    extent=anchor.find('wp:extent',NS)
    if extent is None or not all(0<int(extent.get(k,'0'))/12700<=2000 for k in ('cx','cy')):return None
    blips=root.findall('.//a:blip',NS)
    if len(blips)!=1 or set(blips[0].attrib)!={'{'+NS['r']+'}embed'}:return None
    rid=blips[0].get('{'+NS['r']+'}embed')
    relations=ET.fromstring(package[posixpath.join(posixpath.dirname(part),'_rels',posixpath.basename(part)+'.rels')])
    entries=[r for r in relations if r.get('Id')==rid]
    if len(entries)!=1 or entries[0].get('TargetMode') or not entries[0].get('Type','').endswith('/image'):return None
    target=posixpath.normpath(posixpath.join(posixpath.dirname(part),entries[0].get('Target','')))
    if not target.startswith('word/media/'):return None
    prove_strip(package[target])
    from copy import deepcopy
    clean=ET.Element('{'+NS['w']+'}hdr',nsmap=root.nsmap)
    run=ET.SubElement(ET.SubElement(clean,'{'+NS['w']+'}p'),'{'+NS['w']+'}r')
    run.append(deepcopy(drawings[0]))
    for node in clean.iter():
        if ET.QName(node).localname!='posOffset':node.text=None
        node.tail=None
        for key in list(node.attrib):
            if ET.QName(key).localname in {'descr','title','name','paraId','textId'} or ET.QName(key).localname.startswith('rsid'):
                del node.attrib[key]
    return clean
