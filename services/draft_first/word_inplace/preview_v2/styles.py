"""Template role styles for the template-preserving preview.

The template value wins over the renderer default (including an explicit bold-off), and a
teacher's explicit format applied afterwards still wins over both. One question is not
styled as one block: stem, continuation, options, answer space and material keep their own
source prototypes.
"""
from copy import deepcopy
from lxml import etree as ET
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph

PPR_ORDER = ('pStyle', 'keepNext', 'keepLines', 'pageBreakBefore', 'framePr', 'widowControl',
             'numPr', 'suppressLineNumbers', 'pBdr', 'shd', 'tabs', 'suppressAutoHyphens',
             'kinsoku', 'wordWrap', 'overflowPunct', 'topLinePunct', 'autoSpaceDE', 'autoSpaceDN',
             'bidi', 'adjustRightInd', 'snapToGrid', 'spacing', 'ind', 'contextualSpacing',
             'mirrorIndents', 'suppressOverlap', 'jc', 'textDirection', 'textAlignment',
             'textboxTightWrap', 'outlineLvl', 'divId', 'cnfStyle', 'rPr', 'sectPr')
RPR_ORDER = ('rStyle', 'rFonts', 'b', 'bCs', 'i', 'iCs', 'caps', 'smallCaps', 'strike',
             'dstrike', 'outline', 'shadow', 'emboss', 'imprint', 'noProof', 'snapToGrid',
             'vanish', 'webHidden', 'color', 'spacing', 'w', 'kern', 'position', 'sz',
             'szCs', 'highlight', 'u', 'effect', 'bdr', 'shd', 'fitText', 'vertAlign',
             'rtl', 'cs', 'em', 'lang', 'eastAsianLayout', 'specVanish', 'oMath')
ROLE = {'question': 'stem', 'subquestion': 'subquestion', 'option': 'option',
        'answer_space': 'answer', 'image': 'image'}
ORDER = {'pPr': PPR_ORDER, 'rPr': RPR_ORDER}
# Pagination flow belongs to logical document structure, never incidental template donor paragraphs.
FLOW_PPR_TAGS = {'keepNext', 'pageBreakBefore'}


def _local(tag):
    return tag.rsplit('}', 1)[-1]


def _sort(properties, order):
    position = {name: index for index, name in enumerate(order)}
    children = list(properties)
    children.sort(key=lambda child: position.get(_local(child.tag), len(order)))
    for child in children:
        properties.remove(child)
        properties.append(child)


def _replace(target, source_xml, order):
    """Template children replace same-name renderer children; flow tags stay structure-owned."""
    if not source_xml:
        return
    source = ET.fromstring(source_xml)
    incoming = [child for child in source if not (order is PPR_ORDER and _local(child.tag) in FLOW_PPR_TAGS)]
    tags = {_local(child.tag) for child in incoming}
    for child in list(target):
        if _local(child.tag) in tags:
            target.remove(child)
    for child in incoming:
        target.append(deepcopy(child))
    _sort(target, order)


def _apply(paragraph, prototype):
    from .pinyin_runs import format_generated_pinyin
    _apply_prototype(paragraph, prototype)
    format_generated_pinyin(paragraph)


def _apply_prototype(paragraph, prototype):
    if not prototype:
        return
    ppr = paragraph.find(qn('w:pPr'))
    if ppr is None:
        ppr = paragraph.makeelement(qn('w:pPr'), {})
        paragraph.insert(0, ppr)
    ppr_source = prototype.get('pPr')
    if ppr_source:
        mark = ET.fromstring(ppr_source).find(qn('w:rPr'))
        ppr_mark = None
        if mark is not None:
            ppr_mark = ET.tostring(mark, encoding='unicode')
        _replace(ppr, ppr_source, PPR_ORDER)
        if ppr_mark:
            current = ppr.find(qn('w:rPr'))
            if current is not None:
                ppr.remove(current)
            ppr.append(ET.fromstring(ppr_mark))
            _sort(ppr, PPR_ORDER)
    rpr_source = prototype.get('rPr')
    if not rpr_source:
        return
    for run in paragraph.findall(qn('w:r')):
        rpr = run.find(qn('w:rPr'))
        if rpr is None:
            rpr = run.makeelement(qn('w:rPr'), {})
            run.insert(0, rpr)
        _replace(rpr, rpr_source, RPR_ORDER)


def _bookmarked_node(paragraph, reverse):
    for start in paragraph.findall(qn('w:bookmarkStart')):
        node = reverse.get(start.get(qn('w:name')))
        if node is not None:
            return node
    return None


def _question_of(node, by_id):
    current = node
    while current is not None:
        if current.get('kind') == 'question':
            return current
        current = by_id.get(current.get('parent_id'))
    return None


def _prototype(node, question, styles_for, global_roles):
    global_roles = global_roles or {}
    if node is None:
        return global_roles.get('body') or {}
    key = question['node_id'] if question else node['node_id']
    styles = styles_for.get(key) or {}
    kind = node['kind']
    if kind == 'answer_space':
        return styles.get('continuation') or global_roles.get('body')
    role = ROLE.get(kind)
    if role is None:
        return styles.get('body') or global_roles.get('body')
    return (styles.get(role) or global_roles.get(role)
            or (styles.get('stem') if role == 'subquestion' else None)
            or global_roles.get('body') or {})


def blank_row_nodes(document, content):
    """Map every response-row paragraph to its answer node, including continuation rows."""
    from services.draft_first.blank_space_contract import blank_space_rows, node_bookmark
    by_name = {node_bookmark(node['node_id']): node for node in content['nodes']}
    marking = {}
    for paragraph in document.element.body.iter(qn('w:p')):
        names = [start.get(qn('w:name')) for start in paragraph.findall(qn('w:bookmarkStart'))]
        node = next((by_name[name] for name in names if name in by_name), None)
        if node is None or blank_space_rows(node) is None:
            continue
        current = paragraph
        for _ in range(blank_space_rows(node)):
            if current is None or current.tag != qn('w:p'):
                break
            if current is not paragraph and current.findall(qn('w:bookmarkStart')):
                break
            marking[current] = node
            current = current.getnext()
    return marking


def apply_preview_styles(document, content, generated, styles_for, global_roles):
    """Apply template roles per paragraph, then the teacher's explicit format."""
    from services.draft_first.docx_helpers import node_bookmark
    from services.draft_first.formatting import node_format, paragraph_format
    reverse = {node_bookmark(node['node_id']): node for node in content['nodes']}
    by_id = {node['node_id']: node for node in content['nodes']}
    rows = blank_row_nodes(document, content)
    for element in generated:
        in_table = element.tag == qn('w:tbl')
        for paragraph in element.iter(qn('w:p')):
            node = _bookmarked_node(paragraph, reverse) or rows.get(paragraph)
            question = _question_of(node, by_id) if node else None
            if node is None and in_table:
                continue
            _apply(paragraph, _prototype(node, question, styles_for, global_roles))
            # Template style outranks the author's paper-wide default; explicit node formats still win.
            values = node_format(content, node) if node else {}
            if values:
                paragraph_format(Paragraph(paragraph, document), values)
            if node is not None and paragraph in rows:
                # Response rows keep a fixed minimum height regardless of prose spacing.
                Paragraph(paragraph, document).paragraph_format.line_spacing = Pt(18)


def option_profile(prototype):
    """Source option run profile for the adaptive same-row layout."""
    default = {'family': '宋体', 'size_pt': 12.0, 'bold': False}
    if not prototype or not prototype.get('rPr'):
        return default
    rpr = ET.fromstring(prototype['rPr'])
    fonts = rpr.find(qn('w:rFonts'))
    faces = {_local(key): value for key, value in (fonts.attrib.items() if fonts is not None else [])}
    family = faces.get('eastAsia') or faces.get('ascii') or default['family']
    size = rpr.find(qn('w:sz'))
    size_pt = default['size_pt']
    if size is not None and (size.get(qn('w:val')) or '').isdigit():
        size_pt = int(size.get(qn('w:val'))) / 2
    bold = rpr.find(qn('w:b'))
    is_bold = bold is not None and (bold.get(qn('w:val')) or '1') not in {'0', 'false', 'off'}
    return {'family': family, 'size_pt': size_pt, 'bold': is_bold}
