"""Render current public nodes with template functional roles."""
from docx.oxml.ns import qn

from . import roles
from .styles import _apply as apply_style

SPLIT = {'question', 'subquestion', 'shared_material', 'paragraph'}


def _paragraphs(element):
    return [element] if element.tag == qn('w:p') else list(element.iter(qn('w:p')))


def make_paragraph(document, prototype, value='', node_id=None):
    """Apply the source role after the generated text is present."""
    paragraph = document.add_paragraph()
    if value:
        paragraph.add_run(value)
    apply_style(paragraph._p, prototype)
    if node_id:
        from services.draft_first.node_bookmarks import add_bookmark
        add_bookmark(paragraph._p, node_id)
    return paragraph._p


def insert(anchor, elements):
    """Insert elements before the anchor, preserving the given order."""
    for element in elements:
        anchor.addprevious(element)
    return elements


def paragraph_elements(document, prototype, lines):
    return [make_paragraph(document, prototype, line) for line in lines if line.strip()]


def material_elements(document, node, global_roles):
    """Reading material: subheading, centred article title and body paragraphs."""
    lines = [line for line in (node.get('text') or '').split('\n')]
    line_roles = roles.material_roles(lines)
    elements, table_lines = [], []
    for line, role in zip(lines, line_roles):
        if role == 'table':
            table_lines.append(line)
            continue
        if table_lines:
            elements.extend(_table_elements(document, table_lines))
            table_lines = []
        if not line.strip():
            continue
        prototype = global_roles.get(role) or global_roles.get('body')
        if role == 'title' and global_roles.get('title') is None:
            prototype = _centered(global_roles.get('body'))
        element = make_paragraph(document, prototype, line)
        if role == 'subheading':
            from docx.text.paragraph import Paragraph
            Paragraph(element, document).paragraph_format.keep_with_next = True
        elements.append(element)
    if table_lines:
        elements.extend(_table_elements(document, table_lines))
    if not elements:
        elements.append(make_paragraph(document, global_roles.get('body'), ''))
    from services.draft_first.node_bookmarks import add_bookmark
    from services.draft_first.render_claims import claim_node
    first_para = elements[0] if elements[0].tag == qn('w:p') else next(iter(elements[0].iter(qn('w:p'))))
    add_bookmark(first_para, node['node_id'])
    claim_node(document, node['node_id'], 'preview_v2.material')
    return elements


def _centered(prototype):
    from copy import deepcopy
    from lxml import etree as ET
    if not prototype or not prototype.get('pPr'):
        return prototype
    root = ET.fromstring(prototype['pPr'])
    for child in list(root.findall(qn('w:jc'))):
        root.remove(child)
    jc = ET.SubElement(root, qn('w:jc'))
    jc.set(qn('w:val'), 'center')
    result = dict(prototype)
    result['pPr'] = ET.tostring(root, encoding='unicode')
    return result


def _table_elements(document, lines):
    """Markdown table lines become a real Word table; cells take the body style."""
    from services.draft_first.text_tables import add_node_text
    before = list(document.element.body)
    paragraph = document.add_paragraph()
    add_node_text(document, paragraph, '\n'.join(lines), bold=False)
    created = [element for element in list(document.element.body) if element not in before]
    if not paragraph._p.findall(qn('w:r')) and paragraph._p in created:
        document.element.body.remove(paragraph._p)
        created = [element for element in created if element is not paragraph._p]
    return created


def continuation_elements(document, prototype, lines):
    """Continuation lines become separate paragraphs of the same question type."""
    elements, table_lines = [], []
    for line in lines:
        if line.strip().startswith('|'):
            table_lines.append(line)
            continue
        if table_lines:
            elements.extend(_table_elements(document, table_lines))
            table_lines = []
        if not line.strip():
            continue
        elements.append(make_paragraph(document, prototype, line))
    if table_lines:
        elements.extend(_table_elements(document, table_lines))
    return elements


def answer_elements(document, node, slot_roles, fallback_rows):
    """Answer space keeps the template's visible rule or modest blank rows."""
    from services.draft_first.blank_space_contract import blank_space_rows
    from services.draft_first.answer_lines import render_long_answer
    rows = blank_space_rows(node)
    if rows is None:
        return None
    long = render_long_answer(document, node)
    if long is not None:
        return long
    answer = roles.answer_role(slot_roles)
    if answer == 'rule':
        value = '_' * roles.rule_length(slot_roles)
        prototype = slot_roles.get('rule')
        elements = [make_paragraph(document, prototype, value, node['node_id'])]
        elements.extend(make_paragraph(document, prototype, value) for _ in range(rows - 1))
        return _ensure_min_spacing(document, elements)
    if answer == 'blank':
        elements = [make_paragraph(document, slot_roles.get('blank'), '', node['node_id'])]
        elements.extend(make_paragraph(document, slot_roles.get('blank'), '') for _ in range(rows - 1))
        return _ensure_min_spacing(document, elements)
    return fallback_rows(document, node)


def _ensure_min_spacing(document, elements):
    from docx.shared import Pt
    from docx.text.paragraph import Paragraph
    for element in elements:
        spacing = element.find(qn('w:pPr') + '/' + qn('w:spacing'))
        rule = spacing.get(qn('w:lineRule')) if spacing is not None else None
        val = spacing.get(qn('w:line')) if spacing is not None else None
        line = int(val) if (val or '').isdigit() else 0
        if rule != 'exact' or line < 360:
            Paragraph(element, document).paragraph_format.line_spacing = Pt(18)
    return elements


def blank_rows(document, node):
    """Template has no answer evidence: keep the existing fixed-height response rows."""
    from docx.shared import Pt
    from services.draft_first.blank_space_contract import blank_space_rows
    from services.draft_first.docx_helpers import bookmarked_paragraph
    rows = blank_space_rows(node) or 3
    elements = []
    for index in range(rows):
        paragraph = (bookmarked_paragraph(document, node) if index == 0
                     else document.add_paragraph())
        paragraph.paragraph_format.line_spacing = Pt(18)
        elements.append(paragraph._p)
    return elements


def composite_material(content, node):
    """Cloze/inline-blank materials keep their fixed table layout."""
    refs = node.get('source_refs') or []
    if any(ref in refs for ref in ('presentation:cloze', 'presentation:inline_blank',
                                   'presentation:seven_choose_five')):
        return True
    by_id = {item['node_id']: item for item in content['nodes']}
    ancestor = by_id.get(node.get('parent_id')) or {}
    title = (ancestor.get('text') or '').split('\n')[0]
    return '完形填空' in title or '语法填空' in title or '七选五' in title
