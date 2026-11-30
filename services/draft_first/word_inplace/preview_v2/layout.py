"""Locate header, frame, question slots and heading styles in a source Word template.

The preview renderer keeps the source package (header, score table, writing grid, page
geometry) and maps current questions onto source question slots by order, so a template
whose section/question structure changed is still edited in place instead of rebuilt.
"""
from io import BytesIO

from docx import Document
import re

from docx.oxml.ns import qn

from ..inventory import own_text, read_source
from .markers import PreviewLayoutError, split_markers
from ..numbering import chinese_number


def _frame_start(body, last_question):
    children = [child for child in body if child.tag != qn('w:sectPr')]
    start = children.index(last_question)
    for position in range(start + 1, len(children)):
        child = children[position]
        if child.tag != qn('w:tbl'):
            continue
        columns = len(list(child.iter(qn('w:gridCol'))))
        if not _text_block(child).strip() or columns >= 8:
            return position
    return len(children)


def _all_paragraphs(element):
    return list(element.iter(qn('w:p')))


def _text_block(element):
    return ''.join(own_text(paragraph) for paragraph in _all_paragraphs(element))


def analyze(source, content, *, slot_mapper=None):
    """Return source edit spans; raises when the template cannot be edited safely."""
    index = read_source(source)
    document = Document(BytesIO(source))
    body = document.element.body
    total = sum(1 for node in content['nodes'] if node['kind'] == 'question')
    blank_shell = False
    try:
        question_starts, heading_starts = split_markers(body, total)
        children = [child for child in body if child.tag != qn('w:sectPr')]
        structure = sorted(dict.fromkeys(question_starts + heading_starts), key=lambda element: children.index(element))
        first = children.index(structure[0]) if structure else len(children)
        from .partial_sections import is_part_banner
        while first and (
            (children[first - 1].tag == qn('w:p') and not own_text(children[first - 1]).strip())
            or is_part_banner(children[first - 1])
        ):
            first -= 1
        frame_position = max(
            _frame_start(body, question_starts[-1]) if question_starts else len(children),
            first,
        )
    except PreviewLayoutError:
        from .safety import blank_shell_span
        from .slot_cache import load_slot_mapping
        children = [child for child in body if child.tag != qn('w:sectPr')]
        shell = blank_shell_span(children)
        cached = load_slot_mapping(children) if (shell is None and slot_mapper is None) else None
        if shell is not None:
            first, frame_position = shell
            question_starts, heading_starts, structure = [], [], []
            blank_shell = True
        elif cached is not None:
            first = cached['header_end_index']
            frame_position = cached['frame_start_index']
            question_starts = [children[i] for i in cached['question_start_indices']]
            heading_starts = [children[i] for i in cached['heading_indices']]
            structure = sorted(dict.fromkeys(question_starts + heading_starts), key=lambda element: children.index(element))
        else:
            from .ai_slot_fallback import ai_slot_fallback_enabled, map_nonstandard_layout
            if slot_mapper is None and not ai_slot_fallback_enabled():
                raise
            first, frame_position, question_starts, heading_starts = map_nonstandard_layout(
                children, content, slot_mapper=slot_mapper,
            )
            structure = sorted(dict.fromkeys(question_starts + heading_starts), key=lambda element: children.index(element))
    header = children[:first]
    middle = children[first:frame_position]
    frame = children[frame_position:]
    if not middle and not blank_shell:
        raise PreviewLayoutError('原模板题区为空，无法原位预览')
    slots, heading_donors = [], []
    positions = {element: position for position, element in enumerate(middle)}
    structure_positions = sorted(positions[element] for element in structure
                                 if element in positions)
    for element in structure:
        position = positions.get(element)
        if position is None:
            continue
        if element in heading_starts:
            heading_donors.append(_donor(element))
            if element not in question_starts:
                continue
        stop = next((value for value in structure_positions if value > position), len(middle))
        span = middle[position:stop]
        slots.append({'elements': span, 'paragraphs': [p for item in span for p in _all_paragraphs(item)],
                      'donor': _donor(element)})
    body_donor, material_donor = _body_donors(middle, heading_starts, question_starts)
    preamble = _preamble(index, middle, structure, positions, question_starts)
    from .roles import prototypes
    from .regions import region_paragraphs
    regions = region_paragraphs(middle, structure, positions, question_starts, heading_starts)
    roles = prototypes(regions['preamble'])
    slot_roles = [prototypes(slot['paragraphs']) for slot in slots]
    roles = _prefer_body(roles, regions['preamble'] + [p for slot in slots
                                                      for p in slot['paragraphs']])
    return {'document': document, 'body': body, 'index': index, 'header': header,
            'frame': frame, 'middle': middle, 'slots': slots, 'preamble': preamble,
            'heading_starts': heading_starts, 'heading_donors': heading_donors,
            'body_donor': body_donor, 'roles': roles, 'slot_roles': slot_roles,
            'material_donor': material_donor}


def _preamble(index, middle, structure, positions, question_starts):
    """Template instruction lines between a heading and its first question are kept."""
    from ..safety import classify_text
    structure_positions = sorted(positions[element] for element in structure if element in positions)
    kept = {number: [] for number in range(len(structure_positions))}
    heading_seen = 0
    for element in structure:
        position = positions.get(element)
        if position is None:
            continue
        if element in question_starts:
            continue
        stop = next((value for value in structure_positions if value > position), len(middle))
        for candidate in middle[position + 1:stop]:
            texts = [own_text(paragraph) for paragraph in _all_paragraphs(candidate)]
            action, form, _reason = classify_text(texts)
            # Keep named instructions/labels/rules; blank leftovers from marker splitting are not template text.
            if action == 'preserve' and form in {'instruction', 'label', 'rule'}:
                kept[heading_seen].append(candidate)
        heading_seen += 1
    return kept


def _prefer_body(roles, paragraphs):
    """Prefer a natural body paragraph with first-line indent for continuation text."""
    current = roles.get('body') or {}
    if 'firstLine' in (current.get('pPr') or '') or 'firstLine' in (current.get('pPr') or ''):
        return roles
    from .roles import classify, prototypes
    for paragraph in paragraphs:
        if classify(paragraph) != 'body':
            continue
        candidate = prototypes([paragraph])['body']
        if 'firstLine' in (candidate.get('pPr') or ''):
            roles = {**roles, 'body': candidate}
            break
    return roles


def _donor(element):
    from copy import deepcopy
    return deepcopy(element)


ROLE_MARK = re.compile(r'^\s*(?:[A-H][．.、)）]|\d{1,2}[．.、]|[（(]\d|[①②③④⑤])')


def _body_donors(middle, heading_starts, question_starts):
    """Prefer a passage-like paragraph: not an option, stem, subquestion or answer line."""
    candidates = [element for element in middle
                  if element.tag == qn('w:p') and element not in heading_starts
                  and element not in question_starts]
    for element in candidates:
        text = own_text(element).strip()
        if len(text) >= 12 and not text.startswith('（') and not ROLE_MARK.match(text):
            return _donor(element), _donor(element)
    question = next((element for element in middle if element in question_starts), None)
    donor = _donor(question) if question is not None else None
    if donor is not None:
        for bold in donor.iter(qn('w:b')):
            bold.getparent().remove(bold)
    return donor, donor
