"""Conservative OOXML row-height risks, not a font shaping engine."""


def table_height_risks(table, namespaces):
    w = '{' + namespaces['w'] + '}'
    table_margins = table.find('w:tblPr/w:tblCellMar', namespaces)
    output = []
    for index, row in enumerate(table.findall('w:tr', namespaces)):
        height = row.find('w:trPr/w:trHeight', namespaces)
        if height is None or height.get(w + 'hRule') != 'exact':
            continue
        fixed_pt = int(height.get(w + 'val', '0')) / 20
        cells = []
        for cell_index, cell in enumerate(row.findall('w:tc', namespaces)):
            cell_margins = cell.find('w:tcPr/w:tcMar', namespaces)
            margins = cell_margins if cell_margins is not None else table_margins
            padding_pt = 0
            for side in ['top', 'bottom']:
                value = margins.find('w:' + side, namespaces) if margins is not None else None
                padding_pt += int(value.get(w + 'w', '0')) / 20 if value is not None else 0
            sizes = [int(node.get(w + 'val')) / 2 for node in cell.findall('.//w:sz', namespaces)
                     if node.get(w + 'val', '').isdigit()]
            text = ''.join(t.text or '' for t in cell.findall('.//w:t', namespaces))
            max_size = max(sizes) if sizes else None
            line_heights = [int(node.get(w + 'line')) / 20
                            for node in cell.findall('.//w:spacing', namespaces)
                            if node.get(w + 'lineRule') == 'exact' and node.get(w + 'line', '').isdigit()]
            required = max([max_size or 0] + line_heights)
            cells.append({'cell': cell_index, 'nonempty': bool(text.strip()),
                          'fixed_row_pt': fixed_pt, 'explicit_vertical_padding_pt': padding_pt,
                          'available_text_height_pt': fixed_pt - padding_pt,
                          'max_direct_font_pt': max_size, 'explicit_exact_line_pt': line_heights,
                          'minimum_single_line_requirement_pt': required or None,
                          'risk': 'FONT_HEIGHT_EXCEEDS_AVAILABLE' if text.strip() and required > fixed_pt-padding_pt
                          else 'FIXED_HEIGHT_WRAP_REVIEW' if text.strip() else 'EMPTY_CELL'})
        output.append({'row': index, 'fixed_height_pt': fixed_pt, 'cells': cells,
                       'limitation': 'Ignores glyph shaping/wrapping and inherited style padding; candidate risk only.'})
    return output
