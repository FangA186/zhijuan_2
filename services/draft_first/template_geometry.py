"""Constrain new public tables to the actual native column, not full-page width."""
from docx.oxml.ns import qn
from docx.shared import Twips
from docx.table import Table


def column_width_twips(document):
    section = document.sections[-1]
    available = int((section.page_width - section.left_margin - section.right_margin - (section.gutter or 0)) / 635)
    cols = section._sectPr.find(qn('w:cols'))
    if cols is None:
        return available
    explicit = [int(c.get(qn('w:w'), '0')) for c in cols.findall(qn('w:col'))]
    if explicit and all(width > 0 for width in explicit):
        return min(explicit)
    count = max(1, int(cols.get(qn('w:num'), '1')))
    spacing = int(cols.get(qn('w:space'), '720'))
    return max(1, (available - spacing * (count - 1)) // count)


def fit_public_table(document, element):
    table = Table(element, document)
    width = column_width_twips(document)
    count = len(table.columns)
    table.autofit = False
    for column in table.columns:
        column.width = Twips(width // count)
    for row in table.rows:
        for cell in row.cells:
            cell.width = Twips(width // count)
    for node in element.xpath('./w:tblPr/w:tblW'):
        node.set(qn('w:type'), 'dxa'); node.set(qn('w:w'), str(width))
