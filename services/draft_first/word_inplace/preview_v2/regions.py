"""Paragraphs of each template region, used only as style prototypes (never copied text)."""

def _paragraphs(element):
    from docx.oxml.ns import qn
    if element.tag == qn('w:p'):
        return [element]
    return list(element.iter(qn('w:p')))


def region_paragraphs(middle, structure, positions, question_starts, heading_starts):
    """Split the template middle into preamble paragraphs and question-slot paragraphs."""
    preamble = []
    structure_positions = sorted(positions[element] for element in structure if element in positions)
    heading_seen = 0
    for element in structure:
        position = positions.get(element)
        if position is None:
            continue
        if element in question_starts:
            continue
        stop = next((value for value in structure_positions if value > position), len(middle))
        preamble.extend([paragraph for candidate in middle[position + 1:stop]
                         for paragraph in _paragraphs(candidate)])
        heading_seen += 1
    return {'preamble': preamble, 'headings': heading_seen}
