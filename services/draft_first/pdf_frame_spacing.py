"""Preserve spaced seal captions in PDF engines that collapse vertical tabs."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
import re
from math import ceil
from lxml import etree as ET

W = '{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
CAPTION = '密封线内不得答题'


def pdf_frame_spacing(data):
    from services.template_documents.source_conversion import check_docx_package
    check_docx_package(data)
    with ZipFile(BytesIO(data)) as archive:
        if 'word/settings.xml' not in archive.namelist():
            return data
        settings = ET.fromstring(archive.read('word/settings.xml'), ET.XMLParser(resolve_entities=False, no_network=True))
        stop = settings.find(W + 'defaultTabStop')
        if stop is None or not (stop.get(W + 'val') or '').isdigit():
            return data
        tab_points = int(stop.get(W + 'val')) / 20
        root = ET.fromstring(archive.read('word/document.xml'), ET.XMLParser(resolve_entities=False, no_network=True))
        changed = False
        for paragraph in root.iter(W + 'p'):
            if not any(node.tag == W + 'txbxContent' for node in paragraph.iterancestors()):
                continue
            if paragraph.find(W + 'pPr/' + W + 'tabs') is not None:
                continue
            tokens = ''.join((node.text or '') if node.tag == W + 't' else '\t'
                             for node in paragraph.iter() if node.tag in {W + 't', W + 'tab'})
            match = re.fullmatch('(\\t+)'.join(CAPTION), tokens.strip())
            size = paragraph.find(W + 'pPr/' + W + 'rPr/' + W + 'sz')
            if not match or size is None or not (size.get(W + 'val') or '').isdigit():
                continue
            sizes = {node.get(W + 'val') for node in paragraph.findall(W + 'r/' + W + 'rPr/' + W + 'sz')}
            if len(sizes) > 1:
                continue
            chosen_size = next(iter(sizes)) if sizes else size.get(W + 'val')
            if not (chosen_size or '').isdigit():
                continue
            points = int(chosen_size) / 2
            if not 6 <= points <= 48 or not 0 < tab_points <= 72:
                continue
            gaps = [max(0, round(((ceil(points / tab_points) + len(group) - 1) * tab_points - points) / points))
                    for group in match.groups()]
            if any(gap > 32 for gap in gaps):
                continue
            text = CAPTION[0] + ''.join('\u3000' * gap + char
                                      for gap, char in zip(gaps, CAPTION[1:], strict=True))
            for tab in list(paragraph.iter(W + 'tab')):
                tab.getparent().remove(tab)
            texts = list(paragraph.iter(W + 't'))
            for node in texts:
                node.text = ''
            texts[0].text = text
            changed = True
        if not changed:
            return data
        result = BytesIO()
        with ZipFile(result, 'w', ZIP_DEFLATED) as output:
            for entry in archive.infolist():
                raw = ET.tostring(root, encoding='UTF-8', xml_declaration=True, standalone=True)                     if entry.filename == 'word/document.xml' else archive.read(entry.filename)
                output.writestr(entry, raw)
        return result.getvalue()
