"""Content-order helpers: section roots, question slot mapping, inline answer renderer."""


def top_sections(content):
    from services.draft_first.docx_helpers import roots
    return [node for node in roots(content) if node['kind'] == 'section']


def slot_indices(content):
    """Question order across sections and materials, mapping one-to-one template slots."""
    from services.draft_first.docx_helpers import children, roots
    mapping, index = {}, 0

    def walk(node):
        nonlocal index
        if node['kind'] == 'question':
            mapping[node['node_id']] = index
            index += 1
            return
        for child in children(content, node['node_id']):
            walk(child)

    for root in roots(content):
        walk(root)
    return mapping


def make_answer_renderer(bound, slot_style, pre_styled):
    """Render blank, rule and labelled answer spaces inline at their exact tree positions."""
    from services.draft_first.answer_lines import render_long_answer
    from services.draft_first.blank_space_contract import blank_space_rows
    from services.draft_first.render_claims import claim_node
    from . import blocks

    def render_answer(document, node):
        if node['node_id'] in bound:
            return True
        if blank_space_rows(node) is not None:
            created = blocks.answer_elements(document, node, slot_style, blocks.blank_rows)
            if created:
                pre_styled.update(created)
            claim_node(document, node['node_id'], 'preview_v2.answer_space')
            return True
        created = render_long_answer(document, node)
        if created is not None:
            pre_styled.update(created)
            claim_node(document, node['node_id'], 'preview_v2.long_answer')
            return True
        return False

    return render_answer


def question_style(index, slot_roles):
    if not slot_roles:
        return {}
    return slot_roles[min(index, len(slot_roles) - 1)]
