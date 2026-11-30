"""Transparent, physically legible public figures, preserving the Word image frame."""
from io import BytesIO
import hashlib
import math
import re
from PIL import Image, ImageChops, ImageDraw, ImageOps
from services.scientific_diagrams import validate_spec
from .native_graphic_geometry import bounds, union, panel_regions, body_transform, point
from .native_graphic_text import measure_label, label_mask

VERSION = 'native-public-figure-typesetting.v1'
MIN_POINTS = 6


def transparent(data):
    image = Image.open(BytesIO(data)).convert('RGB')
    r, g, b = image.split()
    if ImageChops.difference(r, g).getbbox() or ImageChops.difference(r, b).getbbox():
        raise ValueError('NATIVE_GRAPHIC_COLOR_UNSUPPORTED')
    result = Image.new('RGBA', image.size, (0, 0, 0, 0)); result.putalpha(ImageOps.invert(r))
    white = Image.new('RGBA', image.size, 'white')
    if Image.alpha_composite(white, result).convert('RGB').tobytes() != image.tobytes():
        raise ValueError('NATIVE_GRAPHIC_ALPHA_PROOF_FAILED')
    return result


def _draw_primitive(draw, item, transform, stroke):
    kind = item['type']
    if kind in {'line', 'polyline', 'arrow'}:
        points = [point(p, transform) for p in item['points']]
        draw.line(points, fill=(0, 0, 0, 255), width=stroke)
        if kind == 'arrow':
            (x0,y0),(x,y) = points; angle = math.atan2(y-y0,x-x0); length = max(stroke*2,6*transform[0])
            head = [(x,y)]+[(x-length*math.cos(angle+s*.5),y-length*math.sin(angle+s*.5)) for s in (-1,1)]
            draw.polygon(head,fill=(0,0,0,255))
    else:
        box = (*point(item['box'][:2], transform), *point(item['box'][2:], transform))
        method = draw.rectangle if kind == 'rect' else draw.ellipse
        method(box, outline=(0,0,0,255), width=stroke)


def native_scientific_png(data, spec, frame_points):
    validate_spec(spec)
    width, height = spec['width'], spec['height']
    if Image.open(BytesIO(data)).size != (width,height): raise ValueError('NATIVE_GRAPHIC_CANVAS_CHANGED')
    fw, fh = frame_points
    if not (fw > 0 and fh > 0): raise ValueError('NATIVE_GRAPHIC_FRAME_INVALID')
    texts = [e for e in spec['elements'] if e['type']=='text']
    size = math.ceil(MIN_POINTS*width/fw)
    if texts and size > 512: raise ValueError('NATIVE_GRAPHIC_TEXT_CAPACITY')
    original_min = min((e['size']*fw/width for e in texts),default=None)
    report = {'version':VERSION,'canvas':[width,height],'frame_points':[fw,fh],
        'original_sha256':hashlib.sha256(data).hexdigest(),'label_count':len(texts),
        'primitive_count':len(spec['elements'])-len(texts),'minimum_label_points':original_min}
    if not texts or original_min >= MIN_POINTS:
        image = transparent(data); report['mode']='verified-transparent-background'
    else:
        image = Image.new('RGBA',(width,height),(0,0,0,0)); draw=ImageDraw.Draw(image)
        regions=panel_regions(spec); labels=[]; transforms={}; stroke=max(2,round(.35*width/fw))
        for panel, region in regions.items():
            nodes=[e for e in spec['elements'] if e['panel']==panel]
            body=union([bounds(e) for e in nodes if e['type']!='text'])
            text_nodes=[e for e in nodes if e['type']=='text']
            if body is None and len(text_nodes)==1:
                item=text_nodes[0]; layout=measure_label(item['text'],max(size,item['size']),region[2]-region[0]-8)
                labels.append((layout,((region[0]+region[2])/2,(region[1]+region[3])/2),region)); continue
            footer=[e for e in text_nodes if body and bounds(e)[1]>=body[3]-1
                    and not re.fullmatch(r'(?:[A-Za-zΑ-Ωα-ω]{1,3}[\d′\'″]*|[甲乙丙丁戊己庚辛])',e['text'])]
            caption=footer[0] if len(footer)==1 else None; reserve=0
            if caption:
                layout=measure_label(caption['text'],max(size,caption['size']),region[2]-region[0]-8)
                reserve=layout['height']+8
                labels.append((layout,((region[0]+region[2])/2,region[3]-reserve/2),region))
            transform=body_transform(body,region,reserve,max(8,stroke+2)) if body else (1,0,0)
            transforms[panel]=transform
            for item in nodes:
                if item['type']!='text': _draw_primitive(draw,item,transform,stroke); continue
                if item is caption: continue
                box=bounds(item); center=point(((box[0]+box[2])/2,(box[1]+box[3])/2),transform)
                layout=measure_label(item['text'],max(size,item['size']),region[2]-region[0]-8)
                allowed=(region[0],region[1],region[2],region[3]-reserve)
                labels.append((layout,center,allowed))
        text_ink=Image.new('L',(width,height),0)
        for layout,center,region in labels:
            mask=label_mask((width,height),layout,center,region)
            if ImageChops.multiply(text_ink,mask).getbbox(): raise ValueError('NATIVE_GRAPHIC_LABEL_OVERLAP')
            image.alpha_composite(Image.composite(Image.new('RGBA',image.size,(0,0,0,255)),Image.new('RGBA',image.size),mask))
            text_ink=ImageChops.lighter(text_ink,mask)
        report.update(mode='physical-label-typesetting',minimum_label_points=min(l['font'].size*fw/width for l,_,_ in labels),
            label_overlap_check='PASS',transforms={str(k):list(v) for k,v in transforms.items()})
    output=BytesIO();image.save(output,format='PNG');result=output.getvalue()
    report['native_sha256']=hashlib.sha256(result).hexdigest()
    return result,report
