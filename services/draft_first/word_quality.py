"""Structural Word checks independent of server-side font/PDF availability."""
from io import BytesIO
from zipfile import ZipFile
from lxml import etree as ET
from .template_quality import normalized, expected_fragments, scored_stems, geometry_signature
from .docx_helpers import node_bookmark


def assert_word_output(source, output, content, grid_bound=None, *, scoring=None, preserved_images=0):
    with ZipFile(BytesIO(output)) as package:
        root = ET.fromstring(package.read('word/document.xml'))
        from .word_inplace.image_parts import assert_image_parts
        assert_image_parts(package, root)
    ns = {'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main',
          'a':'http://schemas.openxmlformats.org/drawingml/2006/main'}
    from .blank_space_contract import assert_blank_spaces
    assert_blank_spaces(root, content, grid_bound)
    text = normalized(''.join(root.xpath('//w:t/text()', namespaces=ns)))
    stems = scored_stems(root, scoring)
    missing = [n['node_id'] for n in content['nodes']
               if any(part not in text for part in expected_fragments(n, stems))]
    if normalized(content['title']) not in text:
        missing.append('$title')
    if missing:
        raise ValueError('Word内容缺失：' + ','.join(missing))
    from .word_integrity import assert_ooxml_tree_integrity
    assert_ooxml_tree_integrity(root, content, grid_bound)
    images = sum(n['kind']=='image' and n.get('asset') is not None for n in content['nodes'])
    if images + preserved_images != len(root.findall('.//a:blip', ns)):
        raise ValueError('题意图片数量不匹配')
    if geometry_signature(source) != geometry_signature(output):
        raise ValueError('纸张或分栏改变')
    if root.xpath('//w:p[.//a:blip]/w:pPr/w:spacing[@w:lineRule="exact"]', namespaces=ns):
        raise ValueError('图片段落使用固定行距，存在裁图风险')
