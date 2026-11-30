"""Populate native score-table geometry using current leaf scores exactly once."""
from copy import deepcopy
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.table import Table


def section_totals(content, scoring):
    nodes = {n['node_id']: n for n in content['nodes']}
    totals = {n['node_id']: 0 for n in content['nodes'] if n['kind'] == 'section' and n['parent_id'] is None}
    for item in (scoring or {}).get('items', []):
        if item['kind'] == 'subtotal' or not item.get('contributes_to_maximum', True):
            continue
        owners = set()
        for identifier in item['owner_node_ids']:
            node = nodes[identifier]
            while node['parent_id'] is not None:
                node = nodes[node['parent_id']]
            owners.add(node['node_id'])
        if len(owners) != 1:
            raise ValueError('评分项跨多个章节，无法无歧义填入总评分表')
        key = owners.pop()
        if item['status'] != 'KNOWN' or item['points_x100'] is None:
            totals[key] = None
        elif totals[key] is not None:
            totals[key] += item['points_x100']
    return totals


def score_columns(content, scoring, sections):
    nodes = {n['node_id']: n for n in content['nodes']}
    def root(identity):
        node = nodes[identity]
        while node['parent_id'] is not None:
            node = nodes[node['parent_id']]
        return node['node_id']
    question_roots = {root(n['node_id']) for n in nodes.values()
                      if n['kind'] in {'question', 'subquestion'}}
    independent = [i for i in scoring['items'] if i['kind'] == 'independent'
                   and i.get('contributes_to_maximum', True)]
    independent_roots = {root(owner) for item in independent for owner in item['owner_node_ids']}
    totals = section_totals(content, {'items': [i for i in scoring['items'] if i['kind'] != 'independent']})
    columns = [(section.get('number_label') or str(index + 1), totals[section['node_id']])
               for index, section in enumerate(sections)
               if section['node_id'] in question_roots or section['node_id'] not in independent_roots]
    for index, item in enumerate(independent):
        text = ' '.join(nodes[owner].get('text', '') for owner in item['owner_node_ids'])
        label = '书写' if '书写' in text else f'独立{index + 1}'
        columns.append((label, item['points_x100'] if item['status'] == 'KNOWN' else None))
    return columns


def score_table(block, document, content, scoring, *, confirmed):
    if block.tag != qn('w:tbl'):
        raise ValueError('总评分表必须绑定原生Word表格')
    clone = deepcopy(block)
    table = Table(clone, document)
    if len(table.rows) < 2 or len(table.rows[0].cells) < 2:
        raise ValueError('总评分表至少需要两行两列作为框架')
    sections = sorted((n for n in content['nodes'] if n['parent_id'] is None), key=lambda n: n['order'])
    scored = confirmed and scoring and scoring.get('status') != 'NOT_APPLICABLE' and scoring.get('items')
    columns = score_columns(content, scoring, sections) if scored else [
        (n.get('number_label') or str(i + 1), None) for i, n in enumerate(sections)]
    from .template_score_table_frame import preserve_score_table
    preserved = preserve_score_table(block, content, columns, scored)
    if preserved is not None:
        return preserved
    headers = ['题号'] + [label for label, _ in columns] + ['总分', '等级']
    maximum = sum(value for _, value in columns) if columns and all(value is not None for _, value in columns) else None
    score_row = ['满分'] + [f'{value / 100:g}' if value is not None else '' for _, value in columns]
    score_row += [f'{maximum / 100:g}' if maximum is not None else '', '']
    output_rows = [headers, score_row, ['得分'] + [''] * (len(headers)-1)] if scored else [headers, ['得分'] + [''] * (len(headers)-1)]
    # Clone native cell/row borders, then replace all source contents and merged geometry.
    row_prototypes = [deepcopy(table.rows[i]._tr) for i in range(2)]
    for row in list(clone.findall(qn('w:tr'))):
        clone.remove(row)
    grid = clone.find(qn('w:tblGrid'))
    widths = [int(c.get(qn('w:w'), '0')) for c in grid] if grid is not None else []
    width = max(1, sum(widths) // len(headers))
    if grid is not None:
        grid.clear()
        for _ in headers:
            col = OxmlElement('w:gridCol'); col.set(qn('w:w'), str(width)); grid.append(col)
    for index, labels in enumerate(output_rows):
        prototype = deepcopy(row_prototypes[0 if index == 0 else 1])
        cells = prototype.findall(qn('w:tc'))
        exemplar = deepcopy(cells[1])
        for cell in cells:
            prototype.remove(cell)
        for label in labels:
            cell = deepcopy(exemplar)
            for child in list(cell):
                if child.tag != qn('w:tcPr'):
                    cell.remove(child)
            for prop in cell.xpath('./w:tcPr/w:gridSpan|./w:tcPr/w:vMerge'):
                prop.getparent().remove(prop)
            for size in cell.xpath('./w:tcPr/w:tcW'):
                size.set(qn('w:w'), str(width)); size.set(qn('w:type'), 'dxa')
            paragraph = OxmlElement('w:p'); run = OxmlElement('w:r'); text = OxmlElement('w:t')
            properties = OxmlElement('w:pPr'); spacing = OxmlElement('w:spacing')
            spacing.set(qn('w:line'),'280'); spacing.set(qn('w:lineRule'),'exact'); properties.append(spacing)
            snap = OxmlElement('w:snapToGrid'); snap.set(qn('w:val'),'0'); properties.append(snap)
            paragraph.append(properties)
            text.text = label; run.append(text); paragraph.append(run); cell.append(paragraph)
            prototype.append(cell)
        clone.append(prototype)
    return clone
