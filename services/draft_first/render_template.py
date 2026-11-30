"""Render current draft nodes into classified native Word framework containers."""
from copy import deepcopy
from io import BytesIO
from docx import Document
from docx.oxml.ns import qn
from docx.enum.section import WD_SECTION
from .container_binding import compile_container_binding
from .template_inventory import source_elements
from .template_source_safety import open_source_docx
from .template_fields import clone_frame, field_values, unique_drawing_ids
from .template_fonts import apply_font_profile
from .docx_helpers import as_bytes, children, score_labels
from .render_student import _render_node


def render_template_docx(source, binding, content, spec, scoring, assets, store, *, confirmed=False, show_scores=False):
    from .paper_delivery import PAPER_ANSWER_NOTICE, PAPER_ONLY, delivery_mode, has_separate_answer_sheet
    compiled = compile_container_binding(source, content, binding['proposal'])
    if binding.get('visual_edits'):
        from .layout_binding_seal import seal_binding
        compiled = seal_binding(compiled, binding['visual_edits'], content, binding['proposal'])
    if compiled != binding:
        raise ValueError('内容或模板绑定已过期，请重新检查版式')
    from .layout_binding_seal import overlay_content
    content = overlay_content(content, binding)
    paper_only = delivery_mode(spec) == PAPER_ONLY
    document = open_source_docx(source)
    from .standard_typography import english_document
    document._draft_english = english_document(spec, content['title'])
    document._draft_composite = True
    document._draft_on_paper = not has_separate_answer_sheet(spec)
    from .template_styles import ensure_public_table_style
    ensure_public_table_style(document)
    blocks, paragraphs = source_elements(document)
    sections = [deepcopy(s._sectPr) for s in document.sections]
    by_id = {n['node_id']: n for n in content['nodes']}
    plan = binding['proposal']
    from .template_title_layout import title_paragraph_values
    title_lines = title_paragraph_values(plan, paragraphs, content['title'])
    from .template_choice_layout import configure_reference_options
    configure_reference_options(document, blocks, plan, binding['typography'])
    if spec.get('_answer_choice_columns') in {1, 2, 3, 4}:
        document._reference_option_columns = spec['_answer_choice_columns']
        document._reference_option_style = binding['typography']['body']
    classified = {e['block_id']: e for e in plan['source_blocks']}
    body = document.element.body
    for child in list(body):
        body.remove(child)
    body.append(deepcopy(sections[0]))
    labels = score_labels(scoring) if confirmed or show_scores else {}
    for item in (scoring or {}).get('items', []) if confirmed or show_scores else []:
        if item['kind'] == 'subtotal' and item['status'] == 'KNOWN' and item['points_x100'] is not None:
            for owner in item['owner_node_ids']:
                labels[owner] = f"（{item['points_x100'] / 100:g}分，小计）"
    block_order = {key:index for index,key in enumerate(blocks)}
    first_section = min(block_order[section['frame_block_id']] for section in plan['sections'])
    for entry in sorted(plan['source_blocks'], key=lambda row:block_order[row['block_id']]):
        from .template_fixed_fields import grade_frame
        grade = grade_frame(blocks[entry['block_id']]) if block_order[entry['block_id']] < first_section else None
        if grade is not None:
            if (content.get('format') or {}).get('show_grade') is False:
                continue
            label = (content.get('format') or {}).get('grade_label')
            if label:
                texts = list(grade.iter(qn('w:t')))
                for text in texts:
                    text.text = ''
                texts[0].text = label
            body.insert(len(body) - 1, grade)
            continue
        if entry['role'] == 'scoreboard':
            from .template_scoreboard import score_table
            body.insert(len(body) - 1, score_table(blocks[entry['block_id']], document, content, scoring, confirmed=confirmed))
        if entry['role'] == 'header':
            values = field_values(spec, content, None, labels, confirmed or bool(labels))
            values['_paragraph_values'] = title_lines
            header = clone_frame(blocks[entry['block_id']], paragraphs,
                                 entry['fields'], values, document,
                                 typography=binding['typography'], trace_ids=True)
            body.insert(len(body) - 1, header)
    from .template_grid import render_grid
    from .template_grid_groups import answer_groups
    from .template_answer_space import render_response_rules
    grid_bindings = answer_groups(blocks, plan)
    def render_answer(document, node):
        if node['node_id'] in grid_bindings:
            first, *continuation = grid_bindings[node['node_id']]
            return render_grid(document, node, first, continuation=continuation)
        return render_response_rules(document, node)
    preserved_frame = frozenset(element for element in body if element.tag != qn('w:sectPr'))
    if paper_only:
        document.add_paragraph(PAPER_ANSWER_NOTICE)
    current_section = 0
    for target in plan['sections']:
        section = by_id[target['node_id']]
        if target['section_index'] != current_section:
            document.add_section(WD_SECTION.NEW_PAGE)
            current_section = target['section_index']
            body.replace(body[-1], deepcopy(sections[current_section]))
        frame = classified[target['frame_block_id']]
        values = field_values(spec, content, section, labels, confirmed)
        body.insert(len(body) - 1, clone_frame(blocks[frame['block_id']], paragraphs,
                                             frame['fields'], values, document, section['node_id'], binding['typography']))
        before = set(body)
        for node in children(content, section['node_id']):
            _render_node(document, content, node, assets, store, labels, render_answer)
        from .template_geometry import fit_public_table
        for node in body:
            if node not in before and node.tag == qn('w:tbl'):
                fit_public_table(document, node)
        from .template_typography import apply_body_style
        apply_body_style(document, [node for node in body if node not in before],
                         blocks[target['body_style_block_id']], content, binding['typography'])
    from services.reference_layout.native_table_layout import allow_table_row_growth
    from .template_bookmarks import mark_generated, restore_public_bookmarks
    mark_generated(document.element, content)
    from .formatting import apply_document_format
    from .template_line_grid import uses_native_line_grid
    apply_document_format(document, content, marginal_text=False,
                          native_line_grid=uses_native_line_grid(document), preserved_frame=preserved_frame)
    from .layout_header_format import apply_header_format
    apply_header_format(body, binding.get('header_format') or {}, document)
    unique_drawing_ids(document.element)
    from lxml import etree as ET
    public_root = ET.fromstring(document.element.xml.encode())
    allow_table_row_growth(public_root)
    from .template_grid import preserve_empty_grid_heights
    preserve_empty_grid_heights(public_root)
    raw = as_bytes(document)
    from services.reference_layout.native_package import sanitized, write_package, referenced_ids
    # New public asset relationships come from trusted add_image; validate and convert
    # their bytes before minimal-package traversal, never reuse source question images.
    from .public_images import public_png
    replacements = {}
    for rid, rel in document.part.rels.items():
        if rel.reltype.endswith('/image') and rid in referenced_ids(document.element):
            replacements[rid] = public_png(rel.target_part.blob)[0]
    from .template_headers import rebuild_frame_header
    package, _ = sanitized(BytesIO(raw), public_root, replacements,
                            expected_image_count=len(replacements), title=content['title'], creator='知卷',
                            header_builder=rebuild_frame_header, center_footer=True)
    output = BytesIO()
    write_package(restore_public_bookmarks(package, content), output)
    final = Document(BytesIO(output.getvalue()))
    from .formatting import paragraph_format, ALIGN
    preferences = content.get('format') or {}
    if preferences.get('header_text'):
        paragraph = final.sections[0].header.add_paragraph(preferences['header_text'])
        paragraph_format(paragraph, preferences)
    for section in final.sections:
        for paragraph in section.footer.paragraphs:
            paragraph_format(paragraph, preferences)
            if preferences.get('footer_alignment') in ALIGN:
                paragraph.alignment = ALIGN[preferences['footer_alignment']]
        if preferences.get('footer_text'):
            paragraph = section.footer.add_paragraph(preferences['footer_text'])
            paragraph_format(paragraph, preferences)
    return apply_font_profile(as_bytes(final))
