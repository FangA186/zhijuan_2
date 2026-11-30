"""Project explicit material owners and parent headings into public leaf components."""
from .native_selectors import flatten_selectors


def semantic_projection(manifest, slots):
    entries = sorted(manifest['entries'], key=lambda e: int(e['paragraph_id'][5:]))
    selectors = [s for e in entries for s in flatten_selectors(e['selectors']) + flatten_selectors(list(e['images'].values()))
                 if not s.startswith('context/')]
    widths, owners = {}, []
    for selector in selectors:
        owner, path = selector.split('/', 1)
        if owner not in slots: raise ValueError('NATIVE_SEMANTIC_OWNER_INVALID')
        if owner not in owners: owners.append(owner)
        if path.startswith('prompt/'):
            widths[owner] = max(widths.get(owner, 0), int(path.split('/')[1]) + 1)
    totals, offsets = {}, {}
    for owner in owners:
        target = slots[owner]
        offsets[owner] = totals.get(target, 0)
        totals[target] = offsets[owner] + widths.get(owner, 0)
    result = {}
    for selector in selectors:
        owner, path = selector.split('/', 1)
        pieces = path.split('/')
        if pieces[0] == 'prompt': pieces[1] = str(int(pieces[1]) + offsets[owner])
        result[selector] = (slots[owner], '/'.join(pieces))
    if len(result) != len(selectors) or len(set(result.values())) != len(result):
        raise ValueError('NATIVE_SEMANTIC_PROJECTION_COLLISION')
    return result


def projection(record):
    if record.get('semantic_profile'):
        return semantic_projection(record['manifest'], record['question_slots'])
    from .native_components import component_projection
    return component_projection(record['manifest'], record['question_slots'])
