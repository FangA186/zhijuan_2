"""Retain verified native line/rectangle student-information strips, never source prose."""
from copy import deepcopy
from lxml import etree as ET
from services.reference_layout.native_model import NS

LABELS = {'装': '装', '订': '订', '线': '线', '装订线': '装订线',
          '班级': '班级', '姓名': '姓名', '学号': '学号', '考号': '考号', '学校': '学校', '': ''}


def rebuild_frame_header(root, *, package=None, part=None):
    if not root.findall('.//w:drawing', NS):
        from services.reference_layout.native_headers import rebuild_header
        return rebuild_header(root, package=package, part=part)
    output = deepcopy(root)
    if output.xpath('.//w:instrText|.//w:object|.//w:altChunk', namespaces=NS):
        raise ValueError('页眉存在未支持的字段或嵌入对象')
    for fallback in output.xpath('//*[local-name()="Fallback"]'):
        fallback.getparent().remove(fallback)
    geometries = output.xpath('//*[local-name()="prstGeom"]')
    if not geometries or len(geometries) > 20 or any(n.get('prst') not in {'rect', 'line'} for n in geometries):
        raise ValueError('页眉不是受支持的直线/矩形装订框')
    if output.xpath('//*[local-name()="custGeom" or local-name()="pic"]'):
        raise ValueError('页眉题图或自由曲线需要单独绑定')
    for paragraph in output.findall('.//w:p', NS):
        texts = [t for t in paragraph.findall('.//w:t', NS)
                 if next(t.iterancestors('{'+NS['w']+'}p')) is paragraph]
        label = ''.join(''.join((t.text or '').split()) for t in texts)
        if label not in LABELS:
            raise ValueError('页眉文字尚未证明为学生信息栏：' + label[:40])
        for index, text in enumerate(texts):
            text.text = LABELS[label] if index == 0 else ''
    # Raster pattern fills are replaced by unfilled native rectangles. Keep all
    # strokes, positions and textbox geometry; no source image is copied through.
    for fill in output.xpath('//*[local-name()="blipFill"]'):
        parent = fill.getparent()
        parent.replace(fill, ET.Element('{http://schemas.openxmlformats.org/drawingml/2006/main}noFill'))
    for node in output.iter():
        for key in list(node.attrib):
            local = ET.QName(key).localname
            if key.startswith('{'+NS['r']+'}'):
                raise ValueError('页眉存在未绑定的外部或图片关系')
            if local in {'descr', 'title', 'name'}:
                node.set(key, 'public-header-frame')
        for key in ('x', 'y', 'cx', 'cy'):
            value = node.get(key)
            if value is not None and (not value.lstrip('-').isdigit() or abs(int(value)) > 25400000):
                raise ValueError('页眉几何坐标无效或超出支持范围')
    return output
