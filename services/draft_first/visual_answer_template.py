"""Rebuild a visual answer-card framework from bounded, validated style parameters."""
from io import BytesIO
from hashlib import sha256
import json
from pathlib import Path
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from .validation import schema_validate
from .template_inventory import template_inventory


def build_visual_template(source_ref, content, description):
    schema = json.loads((Path(__file__).resolve().parents[2] / 'contracts/answer-template-visual-v1.schema.json').read_text())
    schema_validate(description, schema)
    visual = source_ref['visual']
    expected_pages = list(range(1, visual['page_count'] + 1))
    if description['source_sha256'] != source_ref['sha256'] or sorted(description['covered_pages']) != expected_pages:
        raise ValueError('答题卡页图未完整读取或来源不匹配')
    if not description['complete']:
        raise ValueError('答题卡主要版式尚未识别完整：' + description['reason'])
    roots = sorted((n for n in content['nodes'] if n['parent_id'] is None), key=lambda n: n['order'])
    styles = description['section_styles']
    if [s['node_id'] for s in styles] != [n['node_id'] for n in roots] or any(s['source_page'] not in expected_pages for s in styles):
        raise ValueError('答题卡栏目与当前试卷没有完整对应')
    document = Document()
    section = document.sections[0]
    width, height = visual['page_size_pt']
    if not (150 <= width <= 1600 and 150 <= height <= 1600):
        raise ValueError('答题卡尺寸超出支持范围')
    margins = description['margin_pt']
    if width - margins['left'] - margins['right'] < 120 or height - margins['top'] - margins['bottom'] < 120:
        raise ValueError('答题卡边距不留足有效作答区')
    section.page_width, section.page_height = Pt(width), Pt(height)
    for edge, value in margins.items():
        setattr(section, edge + '_margin', Pt(value))
    section._sectPr.find(qn('w:cols')).set(qn('w:num'), str(description['columns']))
    section._sectPr.find(qn('w:cols')).set(qn('w:space'), '360')
    for grid in section._sectPr.findall(qn('w:docGrid')):
        section._sectPr.remove(grid)
    font = description['body_font']
    def paragraph(text, size, bold=False):
        p = document.add_paragraph(text)
        p.paragraph_format.line_spacing = Pt(max(description['line_spacing_pt'], size * 1.2))
        for run in p.runs:
            run.font.name = font; run.font.size = Pt(size); run.bold = bold
            run.font.color.rgb = RGBColor.from_string(description['text_color'])
            run._r.get_or_add_rPr().get_or_add_rFonts().set(qn('w:eastAsia'), font)
        return p
    paragraph('答题卡标题', description['title_size_pt'], True).alignment = {
        'left': WD_ALIGN_PARAGRAPH.LEFT, 'center': WD_ALIGN_PARAGRAPH.CENTER, 'right': WD_ALIGN_PARAGRAPH.RIGHT}[description['title_alignment']]
    descriptors = [('header', 'title')]
    names = {'name':'姓名', 'class':'班级', 'number':'准考证号'}
    fields = [names[f] + '：________' for f in description['identity_fields'] if f in names]
    if fields:
        paragraph('  '.join(fields), description['body_size_pt'])
        descriptors.append(('header', 'student_name'))
    if 'grade' in description['identity_fields']:
        paragraph('等级：________', description['body_size_pt'])
        descriptors.append(('header', 'blank'))
    targets, grids = [], []
    by_id = {n['node_id']: n for n in content['nodes']}
    def owner(node):
        while node.get('parent_id'):
            node = by_id[node['parent_id']]
        return node['node_id']
    for root, style in zip(roots, styles, strict=True):
        frame = len(descriptors)
        paragraph('栏目标题', description['heading_size_pt'], True)
        descriptors.append(('section_frame', 'section_title'))
        body = len(descriptors)
        paragraph('正文样式', description['body_size_pt'])
        descriptors.append(('body_style', None))
        targets.append({'node_id': root['node_id'], 'frame_block_id': f'b{frame}', 'body_style_block_id': f'b{body}', 'section_index': 0})
        spaces = [n for n in content['nodes'] if n['kind'] == 'answer_space' and owner(n) == root['node_id']]
        if style['answer_style'] != 'lines' and spaces:
            index = len(descriptors)
            table = document.add_table(rows=2, cols=style['grid_columns'] if style['answer_style'] == 'grid' else 1)
            table.style = 'Table Grid'
            for row in table.rows:
                row.height = Pt(style['row_height_pt'])
            if style['answer_style'] in {'box', 'grid'}:
                borders = OxmlElement('w:tblBorders')
                for edge in ('top', 'left', 'bottom', 'right', 'insideH', 'insideV'):
                    node = OxmlElement('w:' + edge)
                    node.set(qn('w:val'), 'nil' if style['answer_style'] == 'box' and edge.startswith('inside') else 'single')
                    node.set(qn('w:sz'), '4'); node.set(qn('w:color'), description['border_color']); borders.append(node)
                table._tbl.tblPr.append(borders)
            descriptors.append(('answer_frame', None))
            grids.extend({'node_id': n['node_id'], 'block_id': f'b{index}'} for n in spaces)
    footer = section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    field = OxmlElement('w:fldSimple'); field.set(qn('w:instr'), 'PAGE'); footer._p.append(field)
    output = BytesIO(); document.save(output); source = output.getvalue()
    inventory = template_inventory(source)
    blocks = []
    for block, (role, name) in zip(inventory['blocks'], descriptors, strict=True):
        fields = [{'paragraph_id': p['paragraph_id'], 'field': name} for p in block['paragraphs']] if name else []
        blocks.append({'block_id': block['block_id'], 'role': role, 'fields': fields})
    proposal = {'schema_version': 1, 'source_sha256': sha256(source).hexdigest(), 'source_blocks': blocks,
                'sections': targets, 'answer_frames': grids}
    return source, proposal
