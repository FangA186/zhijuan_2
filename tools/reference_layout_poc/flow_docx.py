"""Zhijuan supplemental editable flow export, explicitly not a layout replica."""
from pathlib import Path


def export_blocks(blocks, target):
    from docx import Document
    from docx.shared import Inches
    document = Document()
    for block in blocks:
        kind = block.get('kind', 'text')
        if kind == 'page_break':
            document.add_page_break()
        elif kind == 'image':
            image = Path(block['path'])
            if not image.is_file():
                raise ValueError(f'Missing parsed image: {image}')
            document.add_picture(str(image), width=Inches(5.8))
        elif kind == 'table':
            rows = block.get('rows', [])
            if rows:
                table = document.add_table(rows=len(rows), cols=max(map(len, rows)))
                table.style = 'Table Grid'
                for row_index, row in enumerate(rows):
                    for column, value in enumerate(row):
                        table.cell(row_index, column).text = str(value)
        elif block.get('text'):
            document.add_paragraph(block['text'])
    document.save(target)
