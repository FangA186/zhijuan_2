"""Restore measured source whitespace in twips without shrinking text or content."""
import math
from lxml import etree as ET
from .native_model import NS,q
from .native_linebox_flow import style_layers


def padding_paragraph(body, before, actual, points):
    candidates = [pid for pid in body if pid in before and pid in actual]
    for pid in reversed(candidates):
        a,b = before[pid],actual[pid]
        height = b.get('height')
        if (a['line_count'] > b['line_count'] and height and b['uniform_height']
                and abs(points - round(points / height) * height) <= .5):
            return pid
    return candidates[-1] if candidates else None


def add_measured_after(files, paragraph, points, *, following=None):
    if not math.isfinite(points) or not 0 < points <= 720:
        raise ValueError('NATIVE_SOURCE_SPACING_DELTA_INVALID')
    attributes = {}
    for layer in style_layers(files, paragraph):
        spacing = layer.find('w:spacing', NS)
        if spacing is not None:
            attributes.update(spacing.attrib)
    if any(key in attributes for key in (q('afterLines'),q('afterAutospacing'))):
        raise ValueError('NATIVE_SOURCE_SPACING_MODE_UNSUPPORTED')
    before = int(attributes.get(q('after'), '0'))
    next_before = 0
    if following is not None:
        if paragraph.getnext() is not following:
            raise ValueError('NATIVE_SOURCE_SPACING_NONADJACENT')
        next_attributes={}
        for layer in style_layers(files,following):
            value=layer.find('w:spacing',NS)
            if value is not None:next_attributes.update(value.attrib)
        if any(k in next_attributes for k in (q('beforeLines'),q('beforeAutospacing'))):
            raise ValueError('NATIVE_SOURCE_SPACING_MODE_UNSUPPORTED')
        next_before=int(next_attributes.get(q('before'),'0'))
    delta = round(points * 20)
    if abs(delta / 20 - points) > .0251:
        raise ValueError('NATIVE_SOURCE_SPACING_GRID_UNSUPPORTED')
    properties = paragraph.find('w:pPr', NS)
    if properties is None:
        properties = ET.Element(q('pPr'));paragraph.insert(0,properties)
    spacing = properties.find('w:spacing', NS)
    if spacing is None:
        spacing = ET.SubElement(properties,q('spacing'))
    after=max(before,next_before)+delta
    spacing.set(q('after'),str(after))
    return {'previous_after_twips':before,'following_before_twips':next_before,
            'added_after_twips':after-before,'added_flow_twips':delta}
