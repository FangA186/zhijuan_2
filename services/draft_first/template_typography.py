"""Inherit source font sizes and bound line-spacing changes for dynamic content."""
from copy import deepcopy
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph


def apply_body_style(document, generated, prototype, content=None, profile=None):
    source = Paragraph(prototype, document)
    props = prototype.find(qn('w:pPr'))
    from .source_typography import paragraph_style, set_run_style
    from .docx_helpers import node_bookmark
    profile = profile or {'body':paragraph_style(prototype, document),'material':paragraph_style(prototype, document)}
    nodes = {n['node_id']:n for n in (content or {}).get('nodes', [])}
    bookmarks = {node_bookmark(key):value for key,value in nodes.items()}
    groups = {n['parent_id'] for n in nodes.values() if n['kind']=='subquestion'}
    current_node = None
    for node in generated:
        for name in node.xpath('.//w:bookmarkStart/@w:name'):
            if name in bookmarks:
                current_node = bookmarks[name]
        if node.tag != qn('w:p'):
            continue
        paragraph = Paragraph(node, document)
        current = node.get_or_add_pPr()
        if props is not None:
            present = {child.tag for child in current}
            for child in props:
                if child.tag not in present and child.tag not in {qn('w:sectPr'),qn('w:rPr')}:
                    current.append(deepcopy(child))
        spacing = getattr(document, '_reference_question_spacing', None)
        if spacing is not None and current_node and current_node['kind'] not in {'answer_space', 'image'}:
            for old_spacing in list(current.findall(qn('w:spacing'))):
                current.remove(old_spacing)
            current.append(deepcopy(spacing))
        # Current nodes already carry explicit labels. Source list numbering
        # must not number every paragraph, material fragment and answer rule.
        for numbering in list(current.findall(qn('w:numPr'))):
            current.remove(numbering)
        numbering = OxmlElement('w:numPr')
        number_id = OxmlElement('w:numId'); number_id.set(qn('w:val'), '0')
        numbering.append(number_id); current.append(numbering)
        # Inline pictures must expand the line; exact text spacing clips images.
        if node.xpath('.//w:drawing|.//w:pict'):
            paragraph.paragraph_format.line_spacing = 1.0
        chosen = profile['body']
        if current_node and current_node['kind']=='paragraph':
            parent = nodes.get(current_node['parent_id'], {})
            if parent.get('kind')=='shared_material' or parent.get('node_id') in groups:
                chosen = profile['material']
        if current_node and current_node['kind']=='shared_material' and current_node['parent_id'] in groups:
            chosen = {**profile['material'],'bold':True}
        for run in paragraph.runs:
            set_run_style(run, chosen)
        from .template_line_grid import explicit_grid_spacing
        explicit_grid_spacing(document, paragraph)
