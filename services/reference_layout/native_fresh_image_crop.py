"""New public PNGs fill the retained frame, never reuse a private source crop."""
import re
from .native_model import NS

PIC = 'http://schemas.openxmlformats.org/drawingml/2006/picture'
A = NS['a']


def clear_fresh_image_crop(blip, relation):
    if (relation is None or relation.get('TargetMode') not in {None,'Internal'}
            or relation.get('Type') != 'http://schemas.openxmlformats.org/officeDocument/2006/relationships/image'
            or blip.get('{'+NS['r']+'}link') is not None):
        raise ValueError('NATIVE_FRESH_IMAGE_SOURCE_UNSAFE')
    fill = blip.getparent()
    if fill.tag not in {'{'+PIC+'}blipFill','{'+A+'}blipFill'} or fill.findall('{'+A+'}blip') != [blip]:
        raise ValueError('NATIVE_FRESH_IMAGE_FILL_AMBIGUOUS')
    crops = fill.findall('.//{'+A+'}srcRect')
    if len(crops)>1 or any(n.getparent() is not fill for n in crops):
        raise ValueError('NATIVE_FRESH_IMAGE_CROP_AMBIGUOUS')
    if not crops: return
    crop=crops[0]
    if set(crop.attrib)-{'l','t','r','b'}:
        raise ValueError('NATIVE_FRESH_IMAGE_CROP_INVALID')
    for value in crop.attrib.values():
        if not re.fullmatch(r'-?\d{1,6}',value) or abs(int(value))>100000:
            raise ValueError('NATIVE_FRESH_IMAGE_CROP_INVALID')
    for name in ('l','t','r','b'): crop.set(name,'0')
