"""Bounded retained shape geometry and exact alternative outer-frame agreement."""
from decimal import Decimal, InvalidOperation
import re
from .native_textbox_policy import V, WP, WPS

VALUES = {
 'position': {'absolute'}, 'text-align': {'left'}, 'visibility': {'visible'},
 'mso-wrap-style': {'square'}, 'mso-position-horizontal': {'absolute'},
 'mso-position-vertical': {'absolute'}, 'mso-position-horizontal-relative': {'margin','text'},
 'mso-position-vertical-relative': {'text'}, 'v-text-anchor': {'top'}}
MEASURES = {'left','top','margin-left','margin-top','width','height','mso-wrap-distance-left',
            'mso-wrap-distance-top','mso-wrap-distance-right','mso-wrap-distance-bottom'}


def pt(value):
    if not isinstance(value, str) or not re.fullmatch(r'-?(?:\d+(?:\.\d*)?|\.\d+)(?:pt)?', value):
        raise ValueError('NATIVE_TEXTBOX_MEASURE_UNSUPPORTED')
    try: result = Decimal(value.removesuffix('pt'))
    except InvalidOperation as exc: raise ValueError('NATIVE_TEXTBOX_MEASURE_UNSUPPORTED') from exc
    if abs(result) > 2000: raise ValueError('NATIVE_TEXTBOX_MEASURE_UNSUPPORTED')
    return result


def vml_frame(shape):
    style = {}
    for declaration in shape.get('style', '').split(';'):
        if not declaration: continue
        if declaration.count(':') != 1: raise ValueError('NATIVE_TEXTBOX_STYLE_UNSUPPORTED')
        name, value = declaration.split(':')
        if name in style: raise ValueError('NATIVE_TEXTBOX_STYLE_UNSUPPORTED')
        if name in VALUES:
            if value not in VALUES[name]: raise ValueError('NATIVE_TEXTBOX_STYLE_UNSUPPORTED')
        elif name in MEASURES: pt(value)
        elif name == 'z-index':
            if not re.fullmatch(r'\d{1,10}', value): raise ValueError('NATIVE_TEXTBOX_STYLE_UNSUPPORTED')
        else: raise ValueError('NATIVE_TEXTBOX_STYLE_UNSUPPORTED')
        style[name] = value
    if style.get('position') != 'absolute' or not {'width','height','margin-left','margin-top'} <= set(style):
        raise ValueError('NATIVE_TEXTBOX_GEOMETRY_UNSUPPORTED')
    if pt(style.get('left', '0')) or pt(style.get('top', '0')):
        raise ValueError('NATIVE_TEXTBOX_GEOMETRY_UNSUPPORTED')
    result = tuple(pt(style[k]) for k in ('margin-left','margin-top','width','height'))
    if min(result[2:]) <= 0: raise ValueError('NATIVE_TEXTBOX_GEOMETRY_UNSUPPORTED')
    if shape.get('type') != '#_x0000_t202': raise ValueError('NATIVE_TEXTBOX_SHAPE_UNSUPPORTED')
    return result, style


def compare_frame(choice, shape):
    ns = {'wp': WP, 'wps': WPS}
    anchors = choice.findall('.//wp:anchor', ns)
    if len(anchors) != 1: raise ValueError('NATIVE_TEXTBOX_ANCHOR_UNSUPPORTED')
    anchor = anchors[0]
    if len({n.tag for n in anchor}) != len(anchor):
        raise ValueError('NATIVE_TEXTBOX_ANCHOR_UNSUPPORTED')
    for item in choice.iter():
        if item.tag in {'{'+WP+'}simplePos', '{http://schemas.openxmlformats.org/drawingml/2006/main}off'}:
            if any(value != '0' for value in item.attrib.values()):
                raise ValueError('NATIVE_TEXTBOX_GEOMETRY_UNSUPPORTED')
    frame, style = vml_frame(shape)
    values = []
    for axis, relation in [('H', {'margin':'margin','text':'column'}), ('V', {'text':'paragraph'})]:
        pos = anchor.find('wp:position'+axis, ns)
        key = 'mso-position-'+('horizontal' if axis == 'H' else 'vertical')+'-relative'
        if pos is None or pos.get('relativeFrom') != relation.get(style.get(key)):
            raise ValueError('NATIVE_TEXTBOX_FRAME_MISMATCH')
        offsets = pos.findall('wp:posOffset', ns)
        if len(offsets) != 1 or not re.fullmatch(r'-?\d{1,10}', offsets[0].text or ''):
            raise ValueError('NATIVE_TEXTBOX_FRAME_MISMATCH')
        values.append(Decimal(offsets[0].text)/12700)
    ext = anchor.find('wp:extent', ns)
    if ext is None: raise ValueError('NATIVE_TEXTBOX_FRAME_MISMATCH')
    for name in ('cx','cy'):
        if not re.fullmatch(r'\d{1,10}', ext.get(name,'')): raise ValueError('NATIVE_TEXTBOX_FRAME_MISMATCH')
        values.append(Decimal(ext.get(name))/12700)
    if tuple(values) != frame: raise ValueError('NATIVE_TEXTBOX_FRAME_MISMATCH')
    if anchor.get('simplePos', '0') != '0' or anchor.get('behindDoc', '0') != '0':
        raise ValueError('NATIVE_TEXTBOX_ANCHOR_UNSUPPORTED')
