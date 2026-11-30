"""Prove one-row Word tables are page/figure layout, not semantic data grids."""
import re
from .native_model import NS,q,text
from .native_printed_labels import MAIN

CAPTION=re.compile(r'^\s*[（(]第\s*\d{1,2}\s*题图[）)]\s*$')


def layout_table(table):
    rows=table.findall(q('tr'))
    if len(rows)!=1:return False
    cells=rows[0].findall(q('tc'))
    if not 2<=len(cells)<=4:return False
    # Visible data grid borders are not layout containers.
    borders=table.findall('w:tblPr/w:tblBorders/*',NS)
    if any(n.get(q('val')) not in {'nil','none'} for n in borders):return False
    numbered_cells=0
    for cell in cells:
        if cell.find('w:tcPr/w:vMerge',NS) is not None:return False
        if any(n.get(q('val')) not in {'nil','none'} for n in cell.findall('w:tcPr/w:tcBorders/*',NS)):return False
        texts=[text(p).strip() for p in cell.findall(q('p')) if text(p).strip()]
        numbered=[v for v in texts if MAIN.match(v) and len(v[MAIN.match(v).end():].strip())>=8]
        if numbered:
            numbered_cells+=1;continue
        if texts and not all(CAPTION.fullmatch(v) for v in texts):return False
        if texts and not cell.findall('.//a:blip',NS):return False
    return numbered_cells>0
