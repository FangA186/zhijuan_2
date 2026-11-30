"""Let existing table rows grow without reducing their original minimum height."""
from .native_model import NS, q


def allow_table_row_growth(root):
    changed = []
    for index, row in enumerate(root.xpath('//w:tr', namespaces=NS), 1):
        for height in row.xpath('./w:trPr/w:trHeight[@w:hRule="exact"]', namespaces=NS):
            changed.append({'row_index': index, 'minimum_height_twips': height.get(q('val'))})
            height.set(q('hRule'), 'atLeast')
    return {'version': 'native-table-minimum-height.v1', 'changed_rows': changed}
