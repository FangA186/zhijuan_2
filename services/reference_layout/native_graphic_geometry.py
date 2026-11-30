"""Panel regions and affine geometry from already validated public primitives."""
from PIL import Image, ImageDraw
from services.diagram_public_render import _font


def union(boxes):
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes)) if boxes else None


def bounds(item):
    if item['type'] == 'text':
        draw = ImageDraw.Draw(Image.new('L', (1, 1)))
        return draw.textbbox((item['x'], item['y']), item['text'], font=_font(item['size'], item['text']))
    if item['type'] in {'rect', 'ellipse'}: return tuple(item['box'])
    points = item['points']; pad = 6 if item['type'] == 'arrow' else 2
    return (min(p[0] for p in points)-pad, min(p[1] for p in points)-pad,
            max(p[0] for p in points)+pad, max(p[1] for p in points)+pad)


def panel_regions(spec):
    boxes = {p: union([bounds(e) for e in spec['elements'] if e['panel'] == p])
             for p in range(spec['panel_count'])}
    result = {}
    for panel, a in boxes.items():
        left, top, right, bottom = 0, 0, spec['width'], spec['height']
        for other, b in boxes.items():
            if other == panel: continue
            if b[2] <= a[0]: left = max(left, (a[0]+b[2])/2)
            if b[0] >= a[2]: right = min(right, (a[2]+b[0])/2)
            if b[3] <= a[1]: top = max(top, (a[1]+b[3])/2)
            if b[1] >= a[3]: bottom = min(bottom, (a[3]+b[1])/2)
        result[panel] = (left, top, right, bottom)
    return result


def body_transform(body, region, reserve, margin):
    left, top, right, bottom = region
    y = max(body[1], top+margin)
    width, height = max(1, body[2]-body[0]), max(1, body[3]-body[1])
    scale = min(1, (right-left-2*margin)/width, (bottom-reserve-margin-y)/height)
    if scale <= 0: raise ValueError('NATIVE_GRAPHIC_BODY_CAPACITY')
    center = min(max((body[0]+body[2])/2, left+margin+width*scale/2), right-margin-width*scale/2)
    return scale, center-scale*(body[0]+body[2])/2, y-scale*body[1]


def point(value, transform):
    scale, x, y = transform
    return value[0]*scale+x, value[1]*scale+y
