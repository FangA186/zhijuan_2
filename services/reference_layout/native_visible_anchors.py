"""Under major-layout policy, bring fully off-page source pictures into normal flow."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as E
from .native_model import NS

WP = 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'


def repair_off_page_pictures(docx):
    with ZipFile(BytesIO(docx)) as archive:
        package = {name: archive.read(name) for name in archive.namelist()}
    root = E.fromstring(package['word/document.xml'])
    sections = root.findall('.//w:sectPr', NS)
    if len(sections) != 1: return docx, []
    size = sections[0].find('w:pgSz', NS)
    if size is None: return docx, []
    width = int(size.get('{'+NS['w']+'}w')) * 635
    repaired = []
    for anchor in root.iter('{'+WP+'}anchor'):
        horizontal = anchor.find('{'+WP+'}positionH')
        offset = horizontal.find('{'+WP+'}posOffset') if horizontal is not None else None
        extent = anchor.find('{'+WP+'}extent')
        if (horizontal is None or horizontal.get('relativeFrom') != 'page' or offset is None
                or extent is None or int(offset.text) < width): continue
        # Fully outside the source page, not an ordinary floating diagram. Preserve
        # image bytes and extent; Word now allocates visible space in its anchor paragraph.
        inline = E.Element('{'+WP+'}inline', distT='0', distB='0', distL='0', distR='0')
        for tag in ('extent', 'effectExtent', 'docPr', 'cNvGraphicFramePr'):
            child = anchor.find('{'+WP+'}'+tag)
            if child is not None: inline.append(child)
        graphic = anchor.find('{'+NS['a']+'}graphic')
        if graphic is None: raise ValueError('NATIVE_OFF_PAGE_GRAPHIC_MISSING')
        inline.append(graphic)
        repaired.append({'source_x_emu': int(offset.text), 'width_emu': width,
                         'action': 'inline_preserving_image_and_extent'})
        anchor.getparent().replace(anchor, inline)
    if not repaired: return docx, []
    package['word/document.xml'] = E.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
    out = BytesIO()
    with ZipFile(out, 'w', ZIP_DEFLATED) as archive:
        for name, data in package.items(): archive.writestr(name, data)
    return out.getvalue(), repaired
