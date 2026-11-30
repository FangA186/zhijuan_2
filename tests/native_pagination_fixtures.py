"""Tiny source-shaped XML and metadata; no source exam or model content."""
from lxml import etree as ET
from services.reference_layout.native_model import NS, q


class Fixture:
    def __init__(self):
        self.root = ET.Element(q('document'), nsmap=NS)
        self.body = ET.SubElement(self.root, q('body'))
        self.paragraphs, self.entries, self.components, self.aliases = {}, [], {}, {}
        self.questions = [{'local_id': 'leaf', 'children': []}, {'local_id': 'other', 'children': []}]
    def paragraph(self, parent, role, *, owner='source', target='leaf', coordinates=None, action='replace'):
        p = ET.SubElement(parent, q('p'))
        pid = 'xml-p' + str(len(self.paragraphs) + 1)
        self.paragraphs[pid] = p
        selector = owner + '/prompt/' + str(len(self.paragraphs))
        entry = {'paragraph_id': pid, 'action': action, 'selectors': [selector] if action == 'replace' else [], 'images': {}}
        self.entries.append(entry)
        if role == 'diagram':
            ET.SubElement(ET.SubElement(ET.SubElement(p, q('r')), q('drawing')), '{' + NS['a'] + '}blip')
            entry.update(selectors=[None, None], images={'rId1': selector})
        else:
            ET.SubElement(ET.SubElement(p, q('r')), q('t')).text = 'text'
        self.components[selector] = {'role': role, 'source_order': len(self.paragraphs), 'table_coordinates': coordinates}
        self.aliases[selector] = target + '/' + selector.split('/', 1)[1]
        return p
    def table(self, row_roles):
        table = ET.SubElement(self.body, q('tbl'))
        table_index = list(self.root.iter(q('tbl'))).index(table)
        for index, roles in enumerate(row_roles):
            row = ET.SubElement(table, q('tr'))
            for role in roles:
                cell = ET.SubElement(row, q('tc'))
                self.paragraph(cell, role, coordinates={'table': table_index, 'row': index})
        return table
    def args(self):
        return self.root, self.paragraphs, {'entries': self.entries}, self.questions, self.components, self.aliases


def keep(p):
    value = p.find('w:pPr/w:keepNext', NS)
    return value.get(q('val')) if value is not None else None
