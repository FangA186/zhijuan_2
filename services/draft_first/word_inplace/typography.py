"""Typography evidence for in-place rendering; no model proposal is required."""
from .inventory import block_lookup


def typography(source, proposal, header, sections, index):
    """Prefer classified source typography; otherwise read it from original paragraphs."""
    if proposal and proposal.get('sections') and proposal.get('source_blocks'):
        from services.draft_first.source_typography import source_typography
        try:
            return source_typography(source, proposal)
        except (KeyError, TypeError, ValueError):
            return None
    from docx.oxml.ns import qn
    from services.draft_first.source_typography import paragraph_style
    from services.draft_first.template_source_safety import open_source_docx
    document = open_source_docx(source)
    paragraphs = {'p%d' % position: element
                  for position, element in enumerate(document.element.body.iter(qn('w:p')))}
    blocks = block_lookup(index)
    question_blocks = [block_id for section in sections for question in section['questions']
                       for block_id in question['block_ids']]
    candidates = [blocks[block_id]['paragraph_ids'][0] for block_id in question_blocks
                  if blocks[block_id].get('paragraph_ids')]
    body = paragraph_style(paragraphs[candidates[0] if candidates else 'p0'], document)
    title = next((paragraph_style(paragraphs[field['paragraph_id']], document, body)
                  for field in header['fields'] if field['field'] == 'title'), body)
    metadata = next((paragraph_style(paragraphs[field['paragraph_id']], document, body)
                     for field in header['fields'] if field['field'] in {'summary', 'author'}),
                    {**body, 'size_pt': 10.0})
    return {'title': title, 'body': body, 'material': body,
            'metadata': metadata, 'heading': {**body, 'bold': True},
            'footer': {**body, 'size_pt': 10.0, 'bold': False}}
