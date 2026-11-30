"""Dynamic private parser/public model fixtures; no acceptance author content."""
from copy import deepcopy
import hashlib
from io import BytesIO

from docx import Document
from docx.enum.section import WD_SECTION
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from PIL import Image

from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import NS, parts


def fixture():
    doc = Document()
    doc.sections[0]._sectPr.find(qn('w:cols')).set(qn('w:num'), '2')
    nodes = []
    def paragraph(text, owner=None, path=None, action='replace'):
        p = doc.add_paragraph(text)
        nodes.append((p._p, owner, path, action))
        return p
    paragraph('原卷标题', 'context', 'title')
    paragraph('原共享材料从旧河岸开始。', 'parent', 'prompt/0')
    p = paragraph('原题1', 'child1', 'prompt/0')
    png = BytesIO()
    Image.new('RGB', (30, 20), 'red').save(png, format='PNG')
    png.seek(0)
    p.add_run().add_picture(png)
    paragraph('原题2', 'child2', 'prompt/0')
    table = doc.add_table(rows=2, cols=1)
    for row, text, path in [(0, '原表头', 'prompt/1/header/0'), (1, '原数据', 'prompt/1/cell/0/0')]:
        cell = table.cell(row, 0)
        cell.text = text
        nodes.append((cell.paragraphs[0]._p, 'child2', path, 'replace'))
    for owner in ('parent', 'child1', 'child2'):
        for _ in range(2):
            paragraph('________________', owner, None, 'blank')
    doc.add_section(WD_SECTION.NEW_PAGE)
    paragraph('原答案PRIVATE_ORIGINAL_ANSWER', None, None, 'exclude')
    output = BytesIO()
    doc.save(output)
    raw = output.getvalue()
    root, paragraphs = source_tree(raw)
    by_node = {node: identifier for identifier, node in paragraphs.items()}
    # Original and reparsed nodes differ: relative paragraph order is fixture-owned.
    ordered_nodes = list(doc.element.iter(qn('w:p')))
    paragraph_ids = {node: f'xml-p{index}' for index, node in enumerate(ordered_nodes, 1)}
    bindings, images = [], {}
    for node, owner, path, action in nodes:
        identifier = paragraph_ids[node]
        current = paragraphs[identifier]
        selectors = [] if action != 'replace' else [
            (f'{owner}/{path}' if owner != 'context' else f'context/{path}'),
            *([None] * (len(parts(current)) - 1))]
        rids = current.xpath('.//a:blip/@r:embed', namespaces=NS)
        refs = {rid: 'child1/prompt/1' for rid in rids}
        images.update(refs)
        bindings.append({'paragraph_id': identifier, 'action': action,
            'selectors': selectors, 'images': refs,
            **({'answer_space_for': owner} if action == 'blank' else {})})
    section = next(identifier for identifier, node in paragraphs.items()
        if node.xpath('./w:pPr/w:sectPr', namespaces=NS))
    child = lambda id: {'id': id, 'number_label': id, 'kind': 'fill_blank', 'score_x100': 100,
        'source_pages': [1], 'answer_space': {'lines': 2, 'height_mm': None}, 'children': []}
    structure = {'schema_version': 1, 'template_id': 'tiny-dynamic-word', 'version': 1,
        'header': {'title': '参考结构', 'total_score_x100': 200, 'duration_minutes': 20,
            'student_fields': [], 'source_region': None},
        'layout': {'paper_size': 'A4', 'columns': 2, 'font_size_pt': 12},
        'sections': [{'id': 's1', 'title': '阅读与拼音', 'score_x100': 200, 'questions': [{
            'id': 'parent', 'number_label': '一', 'kind': 'material_group', 'score_x100': 200,
            'source_pages': [1], 'answer_space': {'lines': 2, 'height_mm': None},
            'material_group_id': 'source-material', 'children': [child('child1'), child('child2')]}]}],
        'material_groups': [{'id': 'source-material', 'question_ids': ['child1', 'child2'], 'source_pages': [1]}],
        'unresolved': []}
    proposal = {'schema_version': 1, 'source_sha256': hashlib.sha256(raw).hexdigest(),
        'student_section_id': section, 'bindings': bindings,
        'asset_semantics': {'child1/prompt/1': {'diagram_kind': 'pinyin',
            'diagram_shape': {'syllable_count': 2, 'blank_count': 2}}}}
    bundle = {'assets': [{'asset_id': 'source1', 'filename': 'tiny.docx',
        'role': 'original', 'storage_key': 'in-memory.docx', 'sha256': proposal['source_sha256']}]}
    return raw, structure, proposal, bundle


def public_response(request):
    candidate = deepcopy(request.input_payload['output_skeleton'])
    public = candidate['public']
    public['prompt'] = [{'type': 'text', 'text': '全新共享材料：春日里，小禾与同伴到图书角整理新书。'}]
    first, second = public['children']
    first['prompt'] = [{'type': 'text', 'text': '请依拼音填写空格。'}, {'type': 'diagram',
        'spec': {'kind': 'pinyin', 'syllables': ['chūn', 'tiān'], 'blank_count': 2}}]
    second['prompt'] = [{'type': 'text', 'text': '请根据材料补全表格。'},
        {'type': 'table', 'headers': ['行动记录'], 'rows': [['整理新书']]}]
    return candidate
