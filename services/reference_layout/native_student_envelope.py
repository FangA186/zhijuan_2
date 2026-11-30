"""Source-proven student boundary; legacy AI bindings cannot publish an analysis appendix."""
import re
from .native_model import NS
from .native_selectors import flatten_selectors


def student_envelope(root, paragraphs, manifest, structure):
    entries = manifest['entries']
    headings = [e for e in entries if re.fullmatch(r'\s*试卷分析\s*[:：]?\s*',
        ''.join(paragraphs[e['paragraph_id']].xpath('.//w:t/text()', namespaces=NS)))]
    if not headings: return set()
    if len(headings) != 1: raise ValueError('NATIVE_STUDENT_BOUNDARY_AMBIGUOUS')
    boundary = int(headings[0]['paragraph_id'][5:])
    before, after = set(), []
    for entry in entries:
        selectors = flatten_selectors(entry.get('selectors') or [])
        selectors += flatten_selectors(list((entry.get('images') or {}).values()))
        if int(entry['paragraph_id'][5:]) < boundary: before.update(s.split('/')[0] for s in selectors)
        else: after.append(entry)
    def leaves(nodes):
        for node in nodes:
            if node.get('children'): yield from leaves(node['children'])
            else: yield node['id']
    required = set(leaves([q for s in structure['sections'] for q in s['questions']]))
    if not required <= before or any(e.get('images') or any('/option/' in s
            for s in flatten_selectors(e.get('selectors') or [])) for e in after):
        raise ValueError('NATIVE_STUDENT_BOUNDARY_COVERAGE_UNPROVEN')
    anchor = paragraphs[headings[0]['paragraph_id']]
    if anchor.getparent() is not root.find('w:body', NS):
        raise ValueError('NATIVE_STUDENT_BOUNDARY_NOT_BODY')
    return {e['paragraph_id'] for e in after}


def remove_appendix(root, paragraphs, excluded):
    if not excluded: return
    first = paragraphs[min(excluded, key=lambda value: int(value[5:]))]
    body = root.find('w:body', NS); start = list(body).index(first)
    for block in list(body)[start:]:
        if block.tag != '{'+NS['w']+'}sectPr': body.remove(block)


def consume_metadata(entry, consume, numbering_roles, numbered, *, include_images=False):
    selectors = flatten_selectors(entry.get('selectors') or [])
    for selector in selectors:
        consume(selector, 'text')
        if selector in (numbering_roles or {}): numbered.add(selector)
    if include_images and entry.get('images'):
        raise ValueError('NATIVE_METADATA_IMAGE_CANNOT_BE_DISCARDED')


def prepare_envelope(root, paragraphs, manifest, structure, context, report=None, aliases=None):
    from .native_exam_captions import exam_captions
    excluded = student_envelope(root, paragraphs, manifest, structure)
    captions = exam_captions(paragraphs, manifest, structure, context)
    remove_appendix(root, paragraphs, excluded)
    if report is not None:
        replaced = {s for e in manifest['entries'] if e['paragraph_id'] in excluded or e['paragraph_id'] in captions
                    for s in flatten_selectors(e.get('selectors') or [])}
        mapping = aliases or {}
        owners = {target.split('/')[0] for source, target in mapping.items() if source in replaced}
        metadata_only = [owner for owner in owners if all(source in replaced
            for source, target in mapping.items() if target.split('/')[0] == owner)]
        report['student_envelope'] = {'excluded_appendix_paragraphs': sorted(excluded),
            'restored_caption_paragraphs': sorted(captions), 'metadata_only_public_owners': metadata_only}
    return excluded, captions


def render_envelope_entry(entry, node, scope, consume, numbering_roles, numbered):
    excluded, captions = scope
    pid = entry['paragraph_id']
    if pid not in excluded and pid not in captions: return False
    consume_metadata(entry, consume, numbering_roles, numbered, include_images=True)
    if pid in captions and pid not in excluded:
        from .native_model import parts
        from .native_text import fill_paragraph
        fill_paragraph(node, [captions[pid]] + [''] * (len(parts(node))-1))
    return True
