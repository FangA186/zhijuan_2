"""Identify inert VML image markers using their surrounding shape representations."""
from services.reference_layout.native_model import NS

VML = 'urn:schemas-microsoft-com:vml'
OFFICE = 'urn:schemas-microsoft-com:office:office'
MC = 'http://schemas.openxmlformats.org/markup-compatibility/2006'
WPS = 'http://schemas.microsoft.com/office/word/2010/wordprocessingShape'


def empty_shape_marker(node):
    # An imagedata with a locator (even an invalid one) must pass normal validation.
    if set(node.attrib) - {f'{{{OFFICE}}}title'} or len(node) or (node.text or '').strip():
        return False
    shape = node.getparent()
    is_line = shape.tag == f'{{{VML}}}line'
    has_textbox = shape.find(f'{{{VML}}}textbox') is not None
    if not is_line and not (shape.tag == f'{{{VML}}}shape' and has_textbox):
        return False
    fallback = next(shape.iterancestors(f'{{{MC}}}Fallback'), None)
    if fallback is None or fallback.getparent().tag != f'{{{MC}}}AlternateContent':
        return False
    # Require independent positive evidence from the modern branch. Pictures and
    # ambiguous groups keep the strict relationship check.
    for choice in fallback.getparent().findall(f'{{{MC}}}Choice'):
        shapes = choice.findall(f'.//{{{WPS}}}wsp')
        if len(shapes) != 1 or choice.find('.//a:blip', NS) is not None:
            continue
        if is_line:
            geom = shapes[0].find('.//a:prstGeom', NS)
            if geom is not None and geom.get('prst') == 'line':
                return True
        elif shapes[0].find(f'{{{WPS}}}txbx') is not None:
            return True
    return False
