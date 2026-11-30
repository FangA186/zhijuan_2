"""Bijective source-owner components projected into merged public material groups."""
from collections import Counter
import re
from .native_selectors import flatten_selectors


def component_projection(manifest, question_slots):
    counts = Counter(question_slots.values())
    entries = manifest['entries']
    if any(count > 1 for count in counts.values()):
        if any(not re.fullmatch(r'xml-p[1-9][0-9]*', entry.get('paragraph_id', '')) for entry in entries):
            raise ValueError('NATIVE_COMPONENT_SOURCE_ANCHOR_REQUIRED')
        entries = sorted(entries, key=lambda entry: int(entry['paragraph_id'][5:]))
    selectors = [selector for entry in entries
        for selector in flatten_selectors(entry['selectors']) + flatten_selectors(list(entry['images'].values()))
        if not selector.startswith('context/')]
    if len(selectors) != len(set(selectors)):
        raise ValueError('NATIVE_COMPONENT_SOURCE_DUPLICATE')
    owners, widths = [], {}
    for selector in selectors:
        owner, path = selector.split('/', 1)
        if owner not in question_slots:
            raise ValueError('NATIVE_COMPONENT_OWNER_MISSING')
        target = question_slots[owner]
        if owner not in owners:
            owners.append(owner)
        if counts[target] > 1:
            if ':slot:' in target or not path.startswith('prompt/'):
                raise ValueError('NATIVE_SHARED_PARENT_COMPONENT_INVALID')
            block = int(path.split('/')[1])
            widths[owner] = max(widths.get(owner, 0), block + 1)
    offsets, totals = {}, {}
    for owner in owners:
        target = question_slots[owner]
        offsets[owner] = totals.get(target, 0) if counts[target] > 1 else 0
        totals[target] = offsets[owner] + widths.get(owner, 0)
    result, used = {}, set()
    for selector in selectors:
        owner, path = selector.split('/', 1)
        pieces = path.split('/')
        if offsets[owner]:
            pieces[1] = str(int(pieces[1]) + offsets[owner])
        projected = (question_slots[owner], '/'.join(pieces))
        if projected in used:
            raise ValueError('NATIVE_COMPONENT_PROJECTION_COLLISION')
        used.add(projected)
        result[selector] = projected
    return result


def remap_public_atoms(atoms, manifest, aliases, selector_aliases=None):
    reverse = {}
    for source, target in aliases.items():
        reverse.setdefault(target, []).append(source)
    if selector_aliases is None:
        if any(len(owners) != 1 for owners in reverse.values()):
            raise ValueError('NATIVE_QUESTION_ALIAS_DUPLICATE')
        remapped = {}
        for key, value in atoms.items():
            owner, suffix = key.split('/', 1)
            source = reverse.get(owner, [owner])[0]
            new_key = f'{source}/{suffix}'
            if new_key in remapped:
                raise ValueError('NATIVE_QUESTION_ALIAS_COLLISION')
            remapped[new_key] = value
        return remapped, reverse
    expected = {selector for entry in manifest['entries']
        for selector in flatten_selectors(entry['selectors']) + flatten_selectors(list(entry['images'].values()))
        if not selector.startswith('context/')}
    if set(selector_aliases) != expected or len(set(selector_aliases.values())) != len(expected):
        raise ValueError('NATIVE_COMPONENT_ALIAS_NOT_BIJECTIVE')
    for source, target in selector_aliases.items():
        if target.split('/', 1)[0] != aliases.get(source.split('/', 1)[0]):
            raise ValueError('NATIVE_COMPONENT_ALIAS_OWNER_CHANGED')
    inverse = {target: source for source, target in selector_aliases.items()}
    if set(atoms) != set(inverse):
        raise ValueError('NATIVE_PUBLIC_CONTENT_UNMAPPED')
    return {inverse[key]: value for key, value in atoms.items()}, reverse
