"""Partial in-place section replacement: update targeted sections, keep untouched ones."""
import re

from docx.oxml.ns import qn

from services.draft_first.docx_helpers import children as node_children, roots
from services.draft_first.render_claims import claim_node
from ..inventory import own_text
from ..numbering import chinese_number
from . import blocks

PART_BANNER_RE = re.compile(r'^\s*第\s*[一二三四五六七八九十\d]+\s*部\s*分')
SECTION_ORD_RE = re.compile(r'^\s*([一二三四五六七八九十]+)\s*[、.．]')


def is_part_banner(element):
    if element.tag != qn('w:p'):
        return False
    return bool(PART_BANNER_RE.match(own_text(element).strip()))


def _section_ordinal(text):
    match = SECTION_ORD_RE.match(text or '')
    if not match:
        return None
    value = chinese_number(match.group(1))
    return value - 1 if value and value >= 1 else None


def _template_section_spans(middle, heading_starts):
    """Return ``(start_idx, end_idx)`` in ``middle`` for each template heading."""
    positions = [middle.index(el) for el in heading_starts if el in middle]
    spans = []
    for idx, start in enumerate(positions):
        end = positions[idx + 1] if idx + 1 < len(positions) else len(middle)
        while end > start + 1 and (
            is_part_banner(middle[end - 1])
            or (middle[end - 1].tag == qn('w:p') and not own_text(middle[end - 1]).strip()
                and end < len(middle) and is_part_banner(middle[end]))
        ):
            end -= 1
        spans.append((start, end))
    return spans


def match_partial_sections(layout, content):
    """Map draft sections to template spans when replacing a strict subset of sections."""
    draft_roots = roots(content)
    headings = layout.get('heading_starts') or []
    middle = layout.get('middle') or []
    if not draft_roots or not headings or len(draft_roots) >= len(headings):
        return None
    if any(root.get('kind') != 'section' for root in draft_roots):
        return None
    spans = _template_section_spans(middle, headings)
    if len(spans) != len(headings):
        return None
    heading_ords = [_section_ordinal(own_text(h)) for h in headings]
    used, matched = set(), []
    for seq, root in enumerate(draft_roots):
        want = _section_ordinal((root.get('text') or '').split('\n')[0])
        target = None
        if want is not None:
            for idx, h_ord in enumerate(heading_ords):
                if h_ord == want and idx not in used:
                    target = idx
                    break
            if target is None and want < len(headings) and want not in used:
                target = want
        if target is None and seq < len(headings) and seq not in used:
            target = seq
        if target is None:
            return None
        used.add(target)
        start, end = spans[target]
        matched.append((root, target, middle[start:end]))
    return matched


def _ensure_keep_next(paragraph):
    """Prevent a section heading from stranding alone at the bottom of a column or page."""
    ppr = paragraph.find(qn('w:pPr'))
    if ppr is None:
        ppr = paragraph.makeelement(qn('w:pPr'))
        paragraph.insert(0, ppr)
    if ppr.find(qn('w:keepNext')) is None:
        ppr.append(paragraph.makeelement(qn('w:keepNext')))
    return paragraph


def render_partial_sections(document, body, content, layout, matched, *,
                            assets, store, labels, slot_roles, arrangements,
                            global_roles, bound, slot_index, styles_for,
                            heading_donors, body_style, mark_clone, render_child):
    """Replace only matched template section spans in place; leave all other sections intact."""
    styled = []
    fallback_anchor = layout['frame'][0] if layout['frame'] else body.find(qn('w:sectPr'))
    for root, target_idx, span in matched:
        anchor = span[-1].getnext() if span else fallback_anchor
        if anchor is None:
            anchor = fallback_anchor
        lines = [line for line in (root.get('text') or '').split('\n') if line.strip()]
        donor = heading_donors[target_idx % len(heading_donors)]
        heading = _ensure_keep_next(mark_clone(donor, lines[0] if lines else '', root['node_id'], heading=True))
        anchor.addprevious(heading)
        claim_node(document, root['node_id'], 'preview_v2.section')
        for kept in layout['preamble'].get(target_idx, []):
            anchor.addprevious(kept)
        for line in lines[1:]:
            anchor.addprevious(blocks.make_paragraph(document, body_style, line))
        for child in node_children(content, root['node_id']):
            ordered, style_elements = render_child(
                document, content, child, assets, store, labels, slot_roles,
                arrangements, global_roles, bound, slot_index, styles_for,
            )
            for element in ordered:
                anchor.addprevious(element)
            styled += style_elements
        for old in span:
            if old.getparent() is body:
                body.remove(old)
    return styled


A_BLIP = '{http://schemas.openxmlformats.org/drawingml/2006/main}blip'


def _count_blips(elements):
    return sum(len(list(el.iter(A_BLIP))) for el in elements)


def render_sections(document, body, content, layout, *, assets, store, labels,
                    slot_roles, arrangements, global_roles, bound, slot_index,
                    styles_for, heading_donors, body_style, mark_clone, render_child):
    """Render either targeted partial section replacements or the full middle region."""
    matched = match_partial_sections(layout, content)
    if matched:
        replaced = {el for _, _, span in matched for el in span}
        kept = [el for el in layout['middle'] if el not in replaced]
        preserved_images = _count_blips(layout['header']) + _count_blips(kept) + _count_blips(layout['frame'])
        styled = render_partial_sections(
            document, body, content, layout, matched, assets=assets, store=store,
            labels=labels, slot_roles=slot_roles, arrangements=arrangements,
            global_roles=global_roles, bound=bound, slot_index=slot_index,
            styles_for=styles_for, heading_donors=heading_donors,
            body_style=body_style, mark_clone=mark_clone, render_child=render_child,
        )
        return styled, preserved_images
    for element in layout['middle']:
        body.remove(element)
    anchor = layout['frame'][0] if layout['frame'] else body.find(qn('w:sectPr'))
    styled, section_index = [], 0
    for root in roots(content):
        if root['kind'] != 'section':
            ordered, style_elements = render_child(
                document, content, root, assets, store, labels, slot_roles,
                arrangements, global_roles, bound, slot_index, styles_for,
            )
            for element in ordered:
                anchor.addprevious(element)
            styled += style_elements
            continue
        lines = [line for line in (root['text'] or '').split('\n') if line.strip()]
        heading = _ensure_keep_next(mark_clone(heading_donors[section_index % len(heading_donors)],
                             lines[0] if lines else '', root['node_id'], heading=True))
        anchor.addprevious(heading)
        claim_node(document, root['node_id'], 'preview_v2.section')
        for kept in layout['preamble'].get(section_index, []):
            anchor.addprevious(kept)
        for line in lines[1:]:
            anchor.addprevious(blocks.make_paragraph(document, body_style, line))
        for child in node_children(content, root['node_id']):
            ordered, style_elements = render_child(
                document, content, child, assets, store, labels, slot_roles,
                arrangements, global_roles, bound, slot_index, styles_for,
            )
            for element in ordered:
                anchor.addprevious(element)
            styled += style_elements
        section_index += 1
    return styled, 0
