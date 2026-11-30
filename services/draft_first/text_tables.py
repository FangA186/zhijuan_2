"""Render simple pipe tables as editable Word tables; retain malformed input as text."""
import re
from docx.oxml import OxmlElement
from docx.oxml.ns import qn


def text_blocks(text, *, with_headers=False):
    lines=text.splitlines();blocks=[];plain=[];index=0
    while index<len(lines):
        if not (lines[index].strip().startswith('|') and lines[index].strip().endswith('|')):
            plain.append(lines[index]);index+=1;continue
        end=index
        while end<len(lines) and lines[end].strip().startswith('|') and lines[end].strip().endswith('|'):
            end+=1
        raw=lines[index:end]
        rows=[[cell.strip().replace(r'\|','|') for cell in re.split(r'(?<!\\)\|',line.strip()[1:-1])] for line in raw]
        valid=len(rows)>=2 and len(rows[0])>=2 and all(len(row)==len(rows[0]) for row in rows)
        if valid:
            if plain:blocks.append(('text','\n'.join(plain)));plain=[]
            header = len(rows)>1 and all(re.fullmatch(r':?-{3,}:?',c) for c in rows[1])
            if header:rows.pop(1)
            blocks.append(('table',rows,header) if with_headers else ('table',rows))
        else:plain.extend(raw)
        index=end
    if plain:blocks.append(('text','\n'.join(plain)))
    return blocks


def add_node_text(document, first_paragraph, text, bold=False):
    blocks=text_blocks(text, with_headers=True)
    if not any(block[0]=='table' for block in blocks):
        first_paragraph.add_run(text).bold=bold;return
    first=True
    for kind,body,*flags in blocks:
        if kind=='text':
            paragraph=first_paragraph if first else document.add_paragraph()
            paragraph.add_run(body).bold=bold
            paragraph.paragraph_format.keep_with_next=True
        else:
            table=document.add_table(rows=1, cols=len(body[0]));table.style='Table Grid'
            for i,row in enumerate(body):
                cells=table.rows[0].cells if i==0 else table.add_row().cells
                for cell,value in zip(cells,row):
                    cell.text=value
                    if i==0 and flags[0]:
                        for run in cell.paragraphs[0].runs:run.bold=True
            if flags[0]:
                props=table.rows[0]._tr.get_or_add_trPr();flag=OxmlElement('w:tblHeader');flag.set(qn('w:val'),'true');props.append(flag)
        first=False
