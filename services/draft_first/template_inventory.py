"""Stable source-block identities for dynamic draft-first template containers."""
from hashlib import sha256
from docx.oxml.ns import qn
from .template_source_safety import open_source_docx


def template_inventory(source):
    return inventory_from_document(source, open_source_docx(source))


def inventory_from_document(source, document):
    body = document.element.body
    paragraphs = list(body.iter(qn('w:p')))
    paragraph_ids = {p: f'p{index}' for index, p in enumerate(paragraphs)}
    blocks, section = [], 0
    for index, block in enumerate(body):
        if block.tag == qn('w:sectPr'):
            continue
        owned = [p for p in paragraphs if p is block or block in p.iterancestors()]
        items = []
        for p in owned:
            # Textboxes are independent paragraphs, not repeated parent text.
            text = ''.join(t.text or '' for t in p.iter(qn('w:t'))
                           if next(t.iterancestors(qn('w:p'))) is p)
            items.append({'paragraph_id': paragraph_ids[p], 'text': text,
                          'in_textbox': any(a.tag == qn('w:txbxContent') for a in p.iterancestors())})
        from services.workbench.vml_fallback import empty_shape_marker
        objects = block.xpath('.//*[local-name()="blip" or local-name()="imagedata" or local-name()="OLEObject"]')
        image_count = sum(not (node.tag == '{urn:schemas-microsoft-com:vml}imagedata'
                               and empty_shape_marker(node)) for node in objects)
        blocks.append({'block_id': f'b{index}', 'kind': block.tag.rsplit('}', 1)[-1],
            'section_index': section, 'paragraphs': items, 'image_count': image_count,
            'tables': len(list(block.iter(qn('w:tbl')))),
            'row_count': len(block.findall(qn('w:tr'))),
            'grid_columns': len(block.findall(qn('w:tblGrid') + '/' + qn('w:gridCol'))),
            'has_section_break': any(True for _ in block.iter(qn('w:sectPr')))})
        if blocks[-1]['has_section_break']:
            section += 1
    return {'source_sha256': sha256(source).hexdigest(), 'blocks': blocks,
            'section_count': len(document.sections)}


def source_elements(document):
    body = document.element.body
    return ({f'b{i}': b for i, b in enumerate(body) if b.tag != qn('w:sectPr')},
            {f'p{i}': p for i, p in enumerate(body.iter(qn('w:p')))})
