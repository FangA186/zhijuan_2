"""Compose a template-preserving preview Word from the current public draft."""
from copy import deepcopy

from docx.oxml.ns import qn

from . import blocks, options, writing_grid
from .plan import make_answer_renderer, question_style, slot_indices
from .layout import analyze
from .metadata import header_text, update_header
from .package import page_overrides, to_docx
from .safety import assert_frame_safe
from services.draft_first.docx_helpers import children as node_children, roots
from services.draft_first.render_claims import attach_claims, claim_node

from .styles import apply_preview_styles, option_profile


def _strip_bookmarks(element):
    for bookmark in list(element.iter(qn('w:bookmarkStart'))) + list(element.iter(qn('w:bookmarkEnd'))):
        bookmark.getparent().remove(bookmark)
    for marker in list(element.iter()):
        for key in list(marker.attrib):
            if 'public-render-runtime' in key:
                marker.attrib.pop(key, None)


def _heading_text(donor, text):
    import re
    from ..inventory import own_text
    source = own_text(donor).strip()
    match = re.match(r'^([一二三四五六七八九十]+、)\s*', source)
    if match and not re.match(r'^[一二三四五六七八九十]+、', text):
        return match.group(1) + text
    return text


def _marked_clone(donor, text, node_id=None, heading=False):
    from ..inventory import own_text
    from ..render import set_paragraph_text
    from services.draft_first.template_bookmarks import mark_node
    if donor is None:
        raise ValueError('原模板缺少可复用的段落样式')
    if heading and own_text(donor) and text:
        text = _heading_text(donor, text)
    clone = deepcopy(donor)
    _strip_bookmarks(clone)
    set_paragraph_text(clone, text)
    if node_id:
        mark_node(clone, node_id)
    return clone


def _generated(document, content, node, assets, store, labels, answer_space_renderer=None):
    from services.draft_first.render_student import _render_node
    body = document.element.body
    before = list(body)
    _render_node(document, content, node, assets or {}, store, labels, answer_space_renderer)
    return [child for child in list(body) if child not in before]


def _render_question(document, content, node, assets, store, labels,
                     slot_style, arrangement, bound, global_roles):
    """Stem and options plus continuation and inline answer spaces for one question."""
    from services.draft_first.letter_layout import is_letter_question
    lines = (node.get('text') or '').split('\n')
    while lines and not lines[0].strip():
        lines.pop(0)
    multiline = len(lines) > 1 and not is_letter_question(document, content, node)
    stem = {**node, 'text': lines[0]} if multiline else node
    if node['kind'] == 'question':
        options.apply(document, arrangement or {'mode': 'adaptive', 'columns': None, 'suffix': '.'},
                      option_profile(slot_style.get('option')))
    pre_styled = set()
    answer_renderer = make_answer_renderer(bound, slot_style, pre_styled)
    generated = _generated(document, content, stem, assets, store, labels, answer_renderer)
    continuation = []
    if multiline:
        style = (slot_style.get('continuation') or slot_style.get('body')
                 or global_roles.get('body'))
        continuation = blocks.continuation_elements(document, style, lines[1:])
    ordered = (generated[:1] if generated else []) + continuation + generated[1:]
    return ordered, [el for el in generated if el not in pre_styled]


def compose(source, content, spec, scoring=None, assets=None, store=None, *, slot_mapper=None):
    """Build the preview package, keeping the source frame and template role styles."""
    layout = analyze(source, content, slot_mapper=slot_mapper)
    assert_frame_safe(source, layout)
    document, body = layout['document'], layout['body']
    claims = attach_claims(document, content)
    header_before = header_text(layout['header'])
    evidence = update_header(layout['header'], content, spec, document)
    global_roles, slot_roles = layout['roles'], layout['slot_roles']
    arrangements = [options.detect(slot['paragraphs']) for slot in layout['slots']]
    from services.draft_first.score_placement import score_position_from_paragraphs
    slot_index = slot_indices(content)
    document._score_positions = {
        node_id: position for node_id, position in (
            (node_id, score_position_from_paragraphs(
                layout['slots'][min(slot_index[node_id], len(layout['slots']) - 1)]['paragraphs']))
            for node_id in slot_index if layout['slots'])
        if position}
    body_style = global_roles.get('body') or _proto(layout['body_donor'])
    bound = writing_grid.bind(document, content, layout['frame'])
    writing_grid.assert_capacity(bound)
    from services.draft_first.standard_typography import english_document
    document._draft_english = english_document(spec, content['title'])
    document._draft_composite = True
    document._inplace_ascii_numbering = True
    document._inherit_template_styles = True
    labels = {}
    if scoring:
        from services.draft_first.docx_helpers import score_labels
        labels = score_labels(scoring)
    heading_donors = layout['heading_donors'] or ([layout['body_donor']]
                   if layout['body_donor'] is not None else [_fallback_heading_donor()])
    styles_for = {}
    from .partial_sections import render_sections
    styled, preserved_images = render_sections(
        document, body, content, layout, assets=assets, store=store, labels=labels,
        slot_roles=slot_roles, arrangements=arrangements, global_roles=global_roles,
        bound=bound, slot_index=slot_index, styles_for=styles_for,
        heading_donors=heading_donors, body_style=body_style,
        mark_clone=_marked_clone, render_child=_render_child,
    )
    claims.assert_complete()
    from services.draft_first.template_bookmarks import mark_generated
    mark_generated(document.element, content)
    apply_preview_styles(document, content, styled, styles_for, global_roles)
    if content.get('_native_teacher_format'):
        from services.draft_first.formatting import apply_document_format
        preamble = [element for group in layout['preamble'].values() for element in group]
        apply_document_format(document, content, format_margins=False,
                              preserved_frame=layout['header'] + layout['frame'] + preamble)
    overrides = page_overrides(source, layout['index'])
    document = to_docx(source, document, content, layout, overrides, bound)
    from .quality import table_signature
    frame_tables = [table_signature(item) for item in layout['frame'] if item.tag == qn('w:tbl')]
    return {'docx': document, 'evidence': evidence, 'header_before': header_before,
            'header_after': header_text(layout['header']), 'frame_tables': frame_tables,
            'writing_grid': bound, 'preserved_images': preserved_images}


def _render_child(document, content, node, assets, store, labels,
                  slot_roles, arrangements, global_roles, bound, slot_index, styles_for):
    if node['kind'] == 'shared_material' and blocks.composite_material(content, node):
        answer_renderer = make_answer_renderer(bound, global_roles, set())
        return _generated(document, content, node, assets, store, labels, answer_renderer), []
    if node['kind'] == 'shared_material':
        ordered = blocks.material_elements(document, node, global_roles)
        styled = []
        for item in node_children(content, node['node_id']):
            child_ordered, child_styled = _render_child(
                document, content, item, assets, store, labels, slot_roles,
                arrangements, global_roles, bound, slot_index, styles_for)
            ordered += child_ordered
            styled += child_styled
        return ordered, styled
    if node['kind'] == 'question':
        index = slot_index.get(node['node_id'], 0)
        style = question_style(index, slot_roles)
        styles_for[node['node_id']] = style
        arrangement = arrangements[min(index, len(arrangements) - 1)] if arrangements else None
        return _render_question(document, content, node, assets, store,
                                labels, style, arrangement, bound, global_roles)
    pre_styled = set()
    elements = _generated(document, content, node, assets, store, labels,
                          make_answer_renderer(bound, global_roles, pre_styled))
    return elements, [el for el in elements if el not in pre_styled]


def _proto(paragraph):
    from ..styles import _proto as prototype
    return prototype(paragraph) if paragraph is not None else {}


def _fallback_heading_donor():
    from docx.oxml import OxmlElement
    paragraph = OxmlElement('w:p')
    run = OxmlElement('w:r')
    rpr = OxmlElement('w:rPr')
    rpr.append(OxmlElement('w:b'))
    run.append(rpr)
    paragraph.append(run)
    return paragraph
