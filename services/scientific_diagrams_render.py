"""Deterministic PNG rendering, with glyph and ink-bound checks before drawing."""
from io import BytesIO
import math
from PIL import Image, ImageDraw
from .scientific_diagrams import validate_spec


def render_scientific(spec):
    from .diagram_public_render import _font, _require_glyphs
    alt = validate_spec(spec)
    image = Image.new('RGB', (spec['width'], spec['height']), 'white')
    draw = ImageDraw.Draw(image)
    panels = {}
    for item in spec['elements']:
        kind = item['type']
        if kind == 'text':
            font = _font(item['size'], item['text']); _require_glyphs(font, item['text'])
            box = draw.textbbox((item['x'], item['y']), item['text'], font=font)
            if box[0] < 2 or box[1] < 2 or box[2] > image.width-2 or box[3] > image.height-2:
                raise ValueError('Scientific label ink outside canvas')
            draw.text((item['x'], item['y']), item['text'], font=font, fill='black')
            ink = box
        elif kind in ('line', 'polyline', 'arrow'):
            points = [tuple(p) for p in item['points']]
            draw.line(points, fill='black', width=2)
            ink = (min(p[0] for p in points)-2, min(p[1] for p in points)-2,
                   max(p[0] for p in points)+2, max(p[1] for p in points)+2)
            if kind == 'arrow':
                (x0, y0), (x, y) = points
                angle = math.atan2(y-y0, x-x0)
                head = [(x, y)] + [(x-6*math.cos(angle+s*.5), y-6*math.sin(angle+s*.5)) for s in (-1, 1)]
                draw.polygon(head, fill='black')
                ink = (min(ink[0], *(p[0] for p in head)), min(ink[1], *(p[1] for p in head)),
                       max(ink[2], *(p[0] for p in head)), max(ink[3], *(p[1] for p in head)))
        else:
            ink = tuple(item['box'])
            if kind == 'rect': draw.rectangle(ink, outline='black', width=2)
            else: draw.ellipse(ink, outline='black', width=2)
        prior = panels.get(item['panel'], ink)
        panels[item['panel']] = (min(prior[0], ink[0]), min(prior[1], ink[1]),
                                 max(prior[2], ink[2]), max(prior[3], ink[3]))
    boxes = list(panels.values())
    for i, a in enumerate(boxes):
        for b in boxes[i+1:]:
            if min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1]):
                raise ValueError('Scientific panel ink bounds overlap')
    output = BytesIO(); image.save(output, format='PNG')
    return output.getvalue(), alt
