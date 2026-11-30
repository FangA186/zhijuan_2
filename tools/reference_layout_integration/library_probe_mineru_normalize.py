"""Normalize observed MinerU native export, retaining HTML merges and logical-page warning."""
import argparse
from html.parser import HTMLParser
import json
from pathlib import Path


class TableRows(HTMLParser):
    def __init__(self):
        super().__init__()
        self.rows, self.spans, self.current, self.cell = [], [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == 'tr':
            self.current = []
            self.rows.append(self.current)
        if tag in ['td', 'th']:
            self.cell = []
            attrs = dict(attrs)
            self.spans.append({'row': len(self.rows)-1, 'cell': len(self.current or []),
                               'rowspan': int(attrs.get('rowspan', '1')), 'colspan': int(attrs.get('colspan', '1'))})
        elif tag in ['p', 'br'] and self.cell is not None:
            self.cell.append('\n')

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ['td', 'th'] and self.cell is not None:
            self.current.append(''.join(self.cell).strip())
            self.cell = None


def text_spans(nodes):
    output = []
    for node in nodes:
        content = node.get('content')
        if node.get('type') == 'text' and isinstance(content, str):
            output.append(content)
        elif isinstance(content, list):
            output.append(text_spans(content))
    return ''.join(output)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--native-directory', required=True, type=Path)
    args = parser.parse_args()
    root = args.native_directory
    data = json.loads((root/'assets-export/middle_json.json').read_text())
    items = []
    for page in data['pages']:
        for block in page['blocks']:
            row = {'native_id': f"logical-page-{page['page_idx']}/block-{block['index']}",
                   'native_logical_page_index': page['page_idx'], 'kind': block['type'],
                   'provenance': [], 'label': block['type']}
            parts = block.get('content', [])
            if block['type'] in ['text', 'footer', 'header']:
                row.update(kind='text', text=text_spans(parts))
            elif block['type'] == 'table':
                html = next((p.get('content','') for p in parts if p['type']=='table_body'), '')
                table = TableRows()
                table.feed(html)
                row.update(rows=table.rows, native_html=html, native_cell_spans=table.spans)
            elif block['type'] == 'image':
                path = next((p.get('image_path') for p in parts if p['type']=='image_body'), None)
                target = (root/'assets-export'/path).resolve() if path else None
                if target and not target.is_relative_to((root/'assets-export').resolve()):
                    raise ValueError('Native exported asset escaped output directory')
                row['image_path'] = str(target) if target and target.is_file() else None
            else:
                row['kind'] = 'unsupported'
            items.append(row)
    result = {'engine':'mineru', 'version':data['metadata']['producer']['version'],
              'native_logical_page_count':len(data['pages']), 'declared_page_metadata':data['metadata'].get('document'),
              'items':items, 'native_page_count_is_physical':False,
              'note':'DOCX logical pages from native section breaks are not the source_conversion rendered PDF pages.'}
    (root/'observed-items.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('NORMALIZED_NATIVE_MINERU',len(items))


if __name__=='__main__':
    main()
