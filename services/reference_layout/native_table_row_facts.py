"""Source-bound table roles, including trusted answer cells cleared later by rendering."""
from .native_model import NS, q
from .native_selectors import flatten_selectors
from .native_pagination import _bindings


def _empty_merged(cell):
    return (not ''.join(cell.xpath('.//w:t/text()', namespaces=NS)).strip()
        and not cell.xpath('.//a:blip|.//w:pict|.//w:object', namespaces=NS)
        and any(cell.find('w:tcPr/w:' + name, NS) is not None for name in ('vMerge', 'hMerge', 'gridSpan')))


def _trusted_blank_cell(cell, entries):
    """Ignore only a whole, same-owner cell whose trusted action will erase source words."""
    owners = set()
    paragraphs = list(cell.iter(q('p')))
    if not paragraphs:
        return None
    for paragraph in paragraphs:
        entry = entries.get(paragraph) or {}
        owner = entry.get('answer_space_for')
        if (entry.get('action') != 'blank' or not isinstance(owner, str) or not owner
                or flatten_selectors(entry.get('selectors') or []) or entry.get('images')
                or any(child.tag not in {q('pPr'), q('r')} for child in paragraph)):
            return None
        for run in paragraph.findall('w:r', NS):
            if any(child.tag not in {q('rPr'), q('t')} for child in run):
                return None
        owners.add(owner)
    return next(iter(owners)) if len(owners) == 1 else None


def row_facts(row, table_index, row_index, entries, components, aliases):
    if row.findall('.//w:tbl', NS):
        return None
    roles, owners, targets, blank_owners = set(), set(), set(), set()
    for cell in row.findall('w:tc', NS):
        blank_owner = _trusted_blank_cell(cell, entries)
        if blank_owner is not None:
            blank_owners.add(blank_owner)
            continue
        for paragraph in cell.findall('.//w:p', NS):
            entry = entries.get(paragraph)
            selectors = flatten_selectors((entry or {}).get('selectors') or [])
            if not selectors and not (entry or {}).get('images') and _empty_merged(cell):
                continue
            bindings = _bindings(entry, components, aliases)
            if not bindings:
                return None
            for selector, component, target in bindings:
                coordinates = component.get('table_coordinates') or {}
                if coordinates.get('table') != table_index or coordinates.get('row') != row_index:
                    return None
                roles.add(component.get('role'))
                owners.add(selector.split('/', 1)[0])
                targets.add(target.split('/', 1)[0])
    if blank_owners and (len(owners) != 1 or blank_owners != owners):
        return None
    return (roles, owners, targets) if roles else None
