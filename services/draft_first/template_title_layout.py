"""Split a current title only where source header text proves its line boundary."""
from docx.oxml.ns import qn


def title_paragraph_values(proposal, paragraphs, title):
    fields = [f for b in proposal['source_blocks'] if b['role'] == 'header' for f in b['fields']]
    titles = [f for f in fields if f['field'] == 'title']
    if len(titles) != 1:
        return {}
    first = titles[0]['paragraph_id']
    start = next(i for i, f in enumerate(fields) if f['paragraph_id'] == first)
    if start + 1 >= len(fields):
        return {}
    next_field = fields[start + 1]
    if next_field['field'] != 'blank':
        return {}
    paragraph = paragraphs[next_field['paragraph_id']]
    suffix = ''.join(t.text or '' for t in paragraph.iter(qn('w:t'))).strip()
    # Never copy source names or invent a subtitle not present in the current title.
    if not suffix or len(suffix) > 40 or not title.endswith(suffix) or title == suffix:
        return {}
    prefix = title[:-len(suffix)].rstrip()
    return {first: prefix, next_field['paragraph_id']: suffix} if prefix else {}
