"""Rebuild safe binding strips from geometry, never retain source header text."""
import re
from lxml import etree as ET
from .native_model import NS, q

V = 'urn:schemas-microsoft-com:vml'
SAFE_STYLE = {'position', 'left', 'margin-left', 'margin-top', 'height', 'width',
    'z-index', 'v-text-anchor', 'mso-width-relative', 'mso-height-relative'}


def rebuild_header(root, *, package=None, part=None):
    """Keep bounded decorative geometry; clear all source text and stale IDs."""
    shapes = root.xpath('//*[local-name()="shape" or local-name()="rect"]')
    if root.findall('.//w:drawing', NS):
        from .native_header_strip import public_strip_header
        strip = public_strip_header(root, package, part)
        if strip is not None: return strip
    if root.xpath('//w:drawing|//w:object|//w:altChunk|//w:instrText', namespaces=NS):
        raise ValueError('NATIVE_HEADER_OBJECT_UNSUPPORTED')
    # The rebuilt header is a fresh minimal tree: stale r: relations (links, old
    # image ids) cannot survive it, so they are dropped rather than rejected.
    output = ET.Element(q('hdr'), nsmap={'w': NS['w'], 'v': V})
    paragraph = ET.SubElement(output, q('p'))
    for index, shape in enumerate(shapes):
        clean = {}
        for declaration in shape.get('style', '').split(';'):
            if not declaration.strip():
                continue
            name, separator, value = declaration.partition(':')
            if not separator or name not in SAFE_STYLE:
                raise ValueError('NATIVE_HEADER_STYLE_UNSUPPORTED')
            if not re.fullmatch(r'[A-Za-z0-9.\-]+', value.strip()):
                raise ValueError('NATIVE_HEADER_STYLE_INVALID')
            if name in {'left', 'margin-left', 'margin-top', 'height', 'width'}:
                if not re.fullmatch(r'-?\d+(?:\.\d+)?pt', value.strip()) or abs(float(value[:-2])) > 2000:
                    raise ValueError('NATIVE_HEADER_GEOMETRY_INVALID')
            clean[name] = value
        run = ET.SubElement(paragraph, q('r'))
        pict = ET.SubElement(run, q('pict'))
        rebuilt = ET.SubElement(pict, '{' + V + '}rect', id=f'student-binding-{index}',
            style=';'.join(f'{key}:{value}' for key, value in clean.items()))
        for key in ('fillcolor', 'filled'):
            value = shape.get(key)
            if value and re.fullmatch(r'#[0-9A-Fa-f]{6}|t|f', value):
                rebuilt.set(key, value)
        width = float(clean.get('width', '0pt')[:-2] or 0)
        height = float(clean.get('height', '0pt')[:-2] or 0)
        if shape.tag == '{' + V + '}shape' and width >= 20 and height >= 8:
            textbox = ET.SubElement(rebuilt, '{' + V + '}textbox',
                style='layout-flow:vertical;mso-layout-flow-alt:bottom-to-top;')
            content = ET.SubElement(textbox, q('txbxContent'))
            para = ET.SubElement(content, q('p'))
            label = ('学校：________ 姓名：________ 班级：________' if width > 35
                     else '…………装…………订…………线…………')
            ET.SubElement(ET.SubElement(para, q('r')), q('t')).text = label
    return output
