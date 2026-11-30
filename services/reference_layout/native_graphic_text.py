"""Bounded full-label layout inside the unchanged native image frame."""
import re
from PIL import Image, ImageDraw
from services.diagram_public_render import _font, _require_glyphs


def measure_label(text, size, width):
    if not 1 <= size <= 512 or width < 8: raise ValueError('NATIVE_GRAPHIC_TEXT_CAPACITY')
    font = _font(size, text); _require_glyphs(font, text)
    draw = ImageDraw.Draw(Image.new('L', (1, 1)))
    tokens = re.findall(r'[A-Za-z0-9₀-₉⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻]+|.', text)
    lines, current = [], ''
    for token in tokens:
        if draw.textlength(token, font=font) > width: raise ValueError('NATIVE_GRAPHIC_TEXT_CAPACITY')
        if current and draw.textlength(current+token, font=font) > width:
            lines.append(current.rstrip()); current = token.lstrip()
        else: current += token
    if current.strip(): lines.append(current.rstrip())
    if ''.join(''.join(lines).split()) != ''.join(text.split()): raise ValueError('NATIVE_GRAPHIC_LABEL_CHANGED')
    boxes = [draw.textbbox((0, 0), line, font=font) for line in lines]
    leading = max(2, round(size*.1))
    return {'font': font, 'lines': lines, 'boxes': boxes,
        'width': max((b[2]-b[0] for b in boxes), default=0),
        'height': sum(b[3]-b[1] for b in boxes) + leading*max(0, len(lines)-1), 'leading': leading}


def label_mask(canvas, label, center, region):
    left, top, right, bottom = region
    if label['width'] > right-left-4 or label['height'] > bottom-top-4:
        raise ValueError('NATIVE_GRAPHIC_TEXT_CAPACITY')
    x = min(max(center[0]-label['width']/2, left+2), right-label['width']-2)
    y = min(max(center[1]-label['height']/2, top+2), bottom-label['height']-2)
    mask = Image.new('L', canvas, 0); draw = ImageDraw.Draw(mask)
    for line, box in zip(label['lines'], label['boxes']):
        line_x = x+(label['width']-(box[2]-box[0]))/2
        draw.text((line_x-box[0], y-box[1]), line, font=label['font'], fill=255)
        y += box[3]-box[1]+label['leading']
    return mask
