"""Preserve ordinary OOXML table geometry; AI still decides the semantic container."""
import copy
from .source_coverage import WORD, MATH, _paragraph_text


def table_cells(root, prefix):
    """Only unmerged, rectangular text tables can become editable cells without guessing."""
    locations = {}
    for index, table in enumerate(root.iter(WORD + 'tbl'), 1):
        rows = [row.findall(WORD + 'tc') for row in table.findall(WORD + 'tr')]
        if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows):
            continue
        unsupported = {WORD + name for name in ('gridSpan', 'vMerge', 'hMerge', 'drawing', 'pict')}
        unsupported.update({MATH + 'oMath', MATH + 'oMathPara'})
        if any(node.tag in unsupported for node in table.iter()) or len(list(table.iter(WORD + 'tbl'))) > 1:
            continue
        table_id = f'{prefix}-t{index}'
        for ri, row in enumerate(rows):
            for ci, cell in enumerate(row):
                for paragraph in cell.findall(WORD + 'p'):
                    if _paragraph_text(paragraph).strip():
                        locations[id(paragraph)] = {'id': table_id, 'row': ri, 'column': ci,
                                                    'rows': len(rows), 'columns': len(rows[0])}
    return locations


def _block_lists(document, private):
    yield document['document']['blocks']
    def questions(items):
        for question in items:
            yield question['blocks']
            for option in question['options']:
                yield option['blocks']
            yield from questions(question['children'])
    for section in document['sections']:
        yield section['blocks']
        for material in section['materials']:
            yield material['blocks']
        yield from questions(section['questions'])
    for answer in private['answers']:
        yield answer['blocks']


def coalesce_tables(payload, segments):
    result = copy.deepcopy(payload)
    tables = {}
    for source in segments:
        if source.get('table_cell') and not source.get('visual_fallback'):
            tables.setdefault(source['table_cell']['id'], []).append(source)
    for items in _block_lists(result['document'], result):
        for table_id, sources in tables.items():
            source_ids = [source['source_id'] for source in sources]
            positions = [index for index, block in enumerate(items)
                         if set(block.get('source_ids', [])) & set(source_ids)]
            if not positions or positions != list(range(min(positions), max(positions) + 1)):
                continue
            blocks = [items[index] for index in positions]
            cited = [sid for block in blocks for sid in block.get('source_ids', [])]
            if cited != source_ids or any(block['type'] != 'text' for block in blocks):
                continue  # A layout table spans different questions or includes other material.
            geometry = sources[0]['table_cell']
            rows = [['' for _ in range(geometry['columns'])] for _ in range(geometry['rows'])]
            for source in sources:
                cell = source['table_cell']
                value = rows[cell['row']][cell['column']]
                rows[cell['row']][cell['column']] = (value + '\n' if value else '') + source['text']
            items[positions[0]:positions[-1] + 1] = [{'id': f'table:{table_id}', 'type': 'table',
                'origin': 'source', 'rows': rows, 'text': None, 'asset_id': None,
                'source_anchor': blocks[0]['source_anchor'], 'source_ids': source_ids}]
    return result
