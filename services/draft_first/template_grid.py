"""Bind empty native writing grids and resize rows without copying source prose."""
from copy import deepcopy
import re
from docx.oxml.ns import qn
from docx.oxml import OxmlElement
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.shared import Pt
from .template_answer_space import RULE
from .docx_helpers import bookmarked_paragraph


def validate_answer_frames(content, proposal, inventory):
    nodes = {n['node_id']: n for n in content['nodes']}
    blocks = {b['block_id']: b for b in inventory['blocks']}
    roles = {b['block_id']: b['role'] for b in proposal['source_blocks']}
    seen = set()
    for mapping in proposal.get('answer_frames', []):
        node = nodes.get(mapping['node_id'])
        block = blocks.get(mapping['block_id'])
        if not node or node['kind'] != 'answer_space' or node['node_id'] in seen:
            raise ValueError('作答网格必须绑定唯一当前answer_space节点')
        if not block or roles[mapping['block_id']] != 'answer_frame' or block['kind'] != 'tbl':
            raise ValueError('作答网格未绑定原生表格')
        if block['grid_columns'] < 1 or block['row_count'] < 2 or block['image_count']:
            raise ValueError('作答网格结构不支持或含未分类题图')
        if any(not re.fullmatch(r'[\s\d（）()字]*', p['text']) for p in block['paragraphs']):
            raise ValueError('作答网格含源题目文字，不能当作空白格保留')
        if not any(RULE.fullmatch(line) for line in node['text'].splitlines()):
            raise ValueError('当前作答区不是独立书写行，需核对网格用途')
        seen.add(node['node_id'])
    mapped = {m['block_id'] for m in proposal.get('answer_frames', [])}
    if any(role == 'answer_frame' and identifier not in mapped for identifier, role in roles.items()):
        raise ValueError('原作答网格没有当前内容绑定')
    writing_grids = [b for b in blocks.values() if b['kind'] == 'tbl'
        and b['grid_columns'] >= 10 and b['row_count'] >= 10 and not b['image_count']
        and all(re.fullmatch(r'[\s\d（）()字]*', p['text']) for p in b['paragraphs'])]
    long_spaces = [n['node_id'] for n in nodes.values() if n['kind'] == 'answer_space'
                   and sum(bool(RULE.fullmatch(line)) for line in n['text'].splitlines()) >= 10]
    if writing_grids and any(identity not in seen for identity in long_spaces):
        raise ValueError('源卷有作文网格，当前长作答区必须绑定原网格，不能丢弃后改成普通文本')


def render_grid(document, node, block, *, continuation=()):
    from .blank_space_contract import blank_space_rows
    required_rows = blank_space_rows(node)
    if required_rows is not None:
        from .template_grid_groups import render_blank_grid
        return render_blank_grid(document, node, [block, *continuation], required_rows)
    lines = node['text'].splitlines()
    count = sum(bool(RULE.fullmatch(line)) for line in lines)
    description = '\n'.join(line for line in lines if not RULE.fullmatch(line))
    paragraph = bookmarked_paragraph(document, node, description)
    paragraph.paragraph_format.keep_with_next = True
    grid = deepcopy(block)
    table = Table(grid, document)
    caption = OxmlElement('w:tblCaption'); caption.set(qn('w:val'),'draft-public-writing-grid')
    grid.find(qn('w:tblPr')).append(caption)
    rows = list(table.rows)
    stride = 1
    if len(rows) >= 2 and rows[0].height and rows[1].height and rows[1].height < rows[0].height * .6:
        stride = 2
    prototypes = [deepcopy(row._tr) for row in rows[:stride]]
    for row in grid.findall(qn('w:tr')):
        grid.remove(row)
    for _ in range(count):
        for prototype in prototypes:
            row = deepcopy(prototype)
            for text in row.iter(qn('w:t')):
                text.text = ''
            for element in row.xpath('.//w:drawing|.//w:pict|.//w:bookmarkStart|.//w:bookmarkEnd'):
                element.getparent().remove(element)
            for element in row.iter(qn('w:p')):
                p = Paragraph(element, document)
                p.paragraph_format.space_before = Pt(0)
                p.paragraph_format.space_after = Pt(0)
                p.paragraph_format.line_spacing = Pt(1)
                snap = OxmlElement('w:snapToGrid'); snap.set(qn('w:val'),'0')
                p._p.get_or_add_pPr().append(snap)
            grid.append(row)
    document.element.body.insert(len(document.element.body) - 1, grid)
    return True


def preserve_empty_grid_heights(root):
    ns={'w':'http://schemas.openxmlformats.org/wordprocessingml/2006/main'}
    from .writing_grid_capacity import GRID_CAPTION, grid_caption
    for table in root.iter(qn('w:tbl')):
        caption = grid_caption(table)
        if caption != GRID_CAPTION and not caption.startswith(GRID_CAPTION + ':'):
            continue
        if any((text.text or '').strip() for text in table.findall('.//w:t',ns)):
            raise ValueError('空白作文格出现非空文字，不能固定行高')
        for height in table.findall('.//w:trHeight',ns):
            height.set(qn('w:hRule'),'exact')
