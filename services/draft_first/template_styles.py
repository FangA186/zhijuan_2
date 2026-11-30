"""Provide missing public-content styles without discarding source styles."""
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def ensure_public_table_style(document):
    if 'Table Grid' in document.styles:
        return
    style = document.styles.add_style('Table Grid', WD_STYLE_TYPE.TABLE)
    properties = OxmlElement('w:tblPr')
    borders = OxmlElement('w:tblBorders')
    for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
        border = OxmlElement('w:' + edge)
        for key, value in [('val', 'single'), ('sz', '4'), ('color', '000000')]:
            border.set(qn('w:' + key), value)
        borders.append(border)
    properties.append(borders)
    style.element.append(properties)
