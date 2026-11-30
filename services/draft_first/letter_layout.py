"""Place letter-writing answer lines between the supplied greeting and sign-off."""
import re
from .docx_helpers import children, bookmarked_paragraph
from .render_claims import claim_node, is_claimed


def _split_letter(node):
    text = node['text']
    closing = re.search(
        r'(?ms)\n((?:Yours(?:\s+(?:sincerely|faithfully))?|Best wishes|Sincerely|Regards),?\s*\n[^\n]+)\s*$',
        text,
    )
    if not closing or not re.search(r'(?m)^Dear[^\n]+\n\s*\Z', text[:closing.start()]):
        return None
    return text[:closing.start()].rstrip(), closing[1].strip()


def is_letter_question(document, content, node):
    """True when node is an English letter question whose single answer_space goes mid-letter."""
    if not getattr(document, '_draft_english', False) or node['kind'] != 'question':
        return False
    parts = children(content, node['node_id'])
    if len(parts) != 1 or parts[0]['kind'] != 'answer_space':
        return False
    if is_claimed(document, parts[0]['node_id']):
        return False
    return _split_letter(node) is not None


def render_letter(document, content, node, labels, answer_space_renderer=None):
    if not is_letter_question(document, content, node):
        return False
    opening, signoff = _split_letter(node)
    space = children(content, node['node_id'])[0]
    from .render_student import _node_text
    first = bookmarked_paragraph(document, node, _node_text({**node, 'text': opening}, labels))
    first.paragraph_format.keep_with_next = True
    claim_node(document, node['node_id'], 'letter_layout')
    from .blank_answer_space import render_blank_answer_space
    if answer_space_renderer and answer_space_renderer(document, space):
        if not is_claimed(document, space['node_id']):
            claim_node(document, space['node_id'], 'letter_layout')
    elif getattr(document, '_draft_on_paper', False) and render_blank_answer_space(document, space):
        claim_node(document, space['node_id'], 'letter_layout')
    else:
        paragraph = bookmarked_paragraph(document, space, space['text'])
        paragraph.paragraph_format.keep_together = False
        claim_node(document, space['node_id'], 'letter_layout')
    document.add_paragraph(signoff)
    return True
