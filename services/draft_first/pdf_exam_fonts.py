"""Declare the reviewed scan's output faces in the new Word package, including its theme."""
from io import BytesIO
from zipfile import ZipFile, ZIP_DEFLATED
from lxml import etree as ET

W='{http://schemas.openxmlformats.org/wordprocessingml/2006/main}'
A='{http://schemas.openxmlformats.org/drawingml/2006/main}'
LATIN='Times New Roman'
BODY='ShuS-SC'
FACES=(LATIN,BODY,'HYKaiTiJ','HYZhongJianHeiJ')


def _xml(node):
    return ET.tostring(node,encoding='UTF-8',xml_declaration=True,standalone=True)


def declare_exam_fonts(data):
    with ZipFile(BytesIO(data)) as z:
        parts={n:z.read(n) for n in z.namelist()}
    styles=ET.fromstring(parts['word/styles.xml'])
    for r in styles.iter(W+'rFonts'):
        for key in list(r.attrib):
            if key.endswith('Theme') or r.get(key) not in FACES:
                del r.attrib[key]
        for script in ('ascii','hAnsi','cs'):
            r.set(W+script, r.get(W+script,LATIN))
        r.set(W+'eastAsia', r.get(W+'eastAsia',BODY))
    parts['word/styles.xml']=_xml(styles)
    if 'word/stylesWithEffects.xml' in parts:
        parts['word/stylesWithEffects.xml']=parts['word/styles.xml']
    fonts=ET.fromstring(parts['word/fontTable.xml'])
    for child in list(fonts):
        fonts.remove(child)
    for face in FACES:
        ET.SubElement(fonts,W+'font',{W+'name':face})
    parts['word/fontTable.xml']=_xml(fonts)
    theme=ET.fromstring(parts['word/theme/theme1.xml'])
    for scheme in theme.iter(A+'fontScheme'):
        for node in scheme.iter():
            if 'typeface' in node.attrib:
                node.set('typeface',LATIN if node.tag in (A+'latin',A+'cs') else BODY)
    parts['word/theme/theme1.xml']=_xml(theme)
    out=BytesIO()
    with ZipFile(out,'w',ZIP_DEFLATED) as z:
        for name,value in parts.items():
            z.writestr(name,value)
    return out.getvalue()
