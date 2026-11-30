"""Apply explicit teacher formatting after inherited template styles."""
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Pt
from docx.text.paragraph import Paragraph
from .docx_helpers import node_bookmark

ALIGN = {'left': WD_ALIGN_PARAGRAPH.LEFT, 'center': WD_ALIGN_PARAGRAPH.CENTER,
         'right': WD_ALIGN_PARAGRAPH.RIGHT, 'justify': WD_ALIGN_PARAGRAPH.JUSTIFY}


def node_format(content, node):
    """Only formats set on this node or its ancestors; excludes the paper-wide author default."""
    by_id = {n['node_id']: n for n in content['nodes']}
    chain, current = [], node
    while current is not None:
        chain.append(current.get('format') or {})
        current = by_id.get(current.get('parent_id'))
    result = {}
    for value in reversed(chain):
        result.update({k: v for k, v in value.items() if v is not None})
    return result


def effective_format(content, node):
    by_id = {n['node_id']: n for n in content['nodes']}
    chain, current = [], node
    while current is not None:
        chain.append(current.get('format') or {})
        current = by_id.get(current.get('parent_id'))
    result = {k:v for k,v in (content.get('format') or {}).items() if v is not None}
    for value in reversed(chain):
        result.update({k:v for k,v in value.items() if v is not None})
    return result


def paragraph_format(paragraph, values):
    fmt = paragraph.paragraph_format
    if values.get('alignment') in ALIGN:
        paragraph.alignment = ALIGN[values['alignment']]
    if values.get('line_spacing') is not None:
        fmt.line_spacing = values['line_spacing']
    for key, attr in [('space_before_pt','space_before'), ('space_after_pt','space_after')]:
        if values.get(key) is not None:
            setattr(fmt, attr, Pt(values[key]))
    for key in ('page_break_before', 'keep_with_next'):
        if values.get(key) is not None:
            setattr(fmt, key, values[key])
    for run in paragraph.runs:
        if values.get('font_size_pt') is not None:
            run.font.size = Pt(values['font_size_pt'])
        if values.get('font_family'):
            fonts = run._r.get_or_add_rPr().get_or_add_rFonts()
            for script in ('ascii','hAnsi','eastAsia','cs'):
                fonts.set(qn('w:'+script), values['font_family'])
        for key in ('bold','italic'):
            if values.get(key) is not None:
                setattr(run.font, key, values[key])


def apply_document_format(document, content, *, marginal_text=True, native_line_grid=False,
                          preserved_frame=(), format_margins=True):
    global_format = content.get('format') or {}
    if not global_format and not any(n.get('format') for n in content['nodes']):
        return
    marked = {node_bookmark(n['node_id']):n for n in content['nodes']}
    current = None
    from .writing_grid_capacity import GRID_CAPTION, grid_caption
    from .template_line_grid import set_proportional_grid_spacing
    for element in document.element.body.iter(qn('w:p')):
        if element in preserved_frame or any(parent in preserved_frame for parent in element.iterancestors()):
            continue
        if any(grid_caption(table).startswith(GRID_CAPTION + ':')
               for table in element.iterancestors(qn('w:tbl'))):
            continue
        for name in element.xpath('./w:bookmarkStart/@w:name'):
            if name in marked:
                current = marked[name]
        values = effective_format(content, current) if current else global_format
        paragraph = Paragraph(element, document)
        paragraph_format(paragraph, values)
        from .blank_space_contract import blank_space_rows
        if current and blank_space_rows(current) is not None:
            # Empty response rows have a fixed minimum independent of inherited
            # prose spacing. Keep the invariant at rendering, not by weakening QA.
            paragraph.paragraph_format.line_spacing = Pt(18)
        elif native_line_grid and values.get('line_spacing') is not None:
            set_proportional_grid_spacing(paragraph, values['line_spacing'])
    if not format_margins:
        return
    seen = set()
    for section in document.sections:
        for part, text_key in ((section.header,'header_text'), (section.footer,'footer_text')):
            if id(part._element) in seen:
                continue
            seen.add(id(part._element))
            if marginal_text and global_format.get(text_key):
                part.add_paragraph(global_format[text_key])
            for paragraph in part.paragraphs:
                paragraph_format(paragraph, global_format)
                if text_key == 'footer_text' and global_format.get('footer_alignment') in ALIGN:
                    paragraph.alignment = ALIGN[global_format['footer_alignment']]

def question_number(number, style='plain'):
    if not number:
        return ''
    return {'plain': str(number) + '.', 'chinese': f'第{number}题',
            'parenthesized': f'（{number}）'}[style]
