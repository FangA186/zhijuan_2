"""Source-proven leaf diagram pairs and bounded header-only table pagination."""
from lxml import etree as ET
from .native_model import NS, q
from .native_selectors import flatten_selectors
from .native_structural_layout import _leaf_questions, _set_keep_next


def _hard_break(node):
    page = node.find('w:pPr/w:pageBreakBefore', NS)
    return (node.find('w:pPr/w:sectPr', NS) is not None
        or bool(node.xpath('.//w:br[@w:type="page" or @w:type="column"]', namespaces=NS))
        or page is not None and page.get(q('val'), '1') not in {'0', 'false', 'off'})


def _bindings(entry, components, aliases):
    if not entry or entry.get('action') != 'replace':
        return None
    selectors = flatten_selectors(entry.get('selectors') or []) + flatten_selectors(list((entry.get('images') or {}).values()))
    result = []
    for selector in selectors:
        component, target = components.get(selector), aliases.get(selector)
        if (not isinstance(component, dict) or component.get('source_order') != int(entry['paragraph_id'][5:])
                or not isinstance(target, str) or '/' not in target):
            return None
        result.append((selector, component, target))
    return result


def _one_owner(bindings, role, leaves):
    if not bindings or any(item[1].get('role') != role for item in bindings):
        return None
    owners = {(s.split('/', 1)[0], target.split('/', 1)[0]) for s, _, target in bindings}
    if len(owners) != 1:
        return None
    owner = next(iter(owners))
    if owner[1] not in leaves or any(not t.split('/', 1)[1].startswith('prompt/') for _, _, t in bindings):
        return None
    return owner


def _diagram_pairs(root, entries, components, aliases, leaves):
    blocks, result = list(root.find('w:body', NS)), []
    for stem, image in zip(blocks, blocks[1:]):
        if stem.tag != q('p') or image.tag != q('p') or _hard_break(stem) or _hard_break(image):
            continue
        first, second = entries.get(stem), entries.get(image)
        if not first or not second or first.get('images') or len(second.get('images') or {}) != 1:
            continue
        if (flatten_selectors(second.get('selectors') or [])
                or ''.join(image.xpath('.//w:t/text()', namespaces=NS)).strip()
                or len(image.xpath('.//a:blip', namespaces=NS)) != 1):
            continue
        owner = _one_owner(_bindings(first, components, aliases), 'question_stem', leaves)
        if owner is None or owner != _one_owner(_bindings(second, components, aliases), 'diagram', leaves):
            continue
        _set_keep_next(stem, True)
        _set_keep_next(image, False)
        result.append([first['paragraph_id'], second['paragraph_id']])
    return result


def apply_native_pagination(root, paragraphs, manifest, questions, components, aliases):
    """No content, dimensions, merge, row-height or page-gate changes."""
    report = {'version': 'native-pagination.v1', 'diagram_pairs': [], 'tables': []}
    if not isinstance(components, dict) or not isinstance(aliases, dict):
        return report
    entries = {paragraphs[e['paragraph_id']]: e for e in manifest['entries']}
    report['diagram_pairs'] = _diagram_pairs(root, entries, components, aliases, _leaf_questions(questions))
    from .native_table_pagination import table_pagination
    report['tables'] = table_pagination(root, entries, components, aliases, _leaf_questions(questions))
    return report
