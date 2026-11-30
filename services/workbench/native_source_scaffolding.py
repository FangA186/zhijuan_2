"""Deterministic initial-binding scaffolding from independently proven source facts.

No question mapping is inferred. Empty anchors and whitelisted exam metadata are
system-owned; all nonempty question/image selectors still face full admission.
"""
from copy import deepcopy
import re
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import parts, q, NS
from services.reference_layout.native_selectors import flatten_selectors
from .native_prelude_facts import source_prelude_parts


def normalize_scaffolding(source, structure, payload):
    value = deepcopy(payload)
    _, paragraphs = source_tree(source)
    bindings = value['bindings']
    by_id = {row['paragraph_id']: row for row in bindings}
    if len(by_id) != len(bindings): raise ValueError('NATIVE_BINDING_DUPLICATE')
    original = [s for row in bindings for s in flatten_selectors(row['selectors'])
                + flatten_selectors([image['selector'] for image in row['images']])]
    if len(original) != len(set(original)): raise ValueError('NATIVE_SELECTOR_DUPLICATE')
    proofs = source_prelude_parts(source, structure)
    proven = {}
    for proof in proofs: proven.setdefault(proof['paragraph_id'], set()).add(proof['part_index'])
    for pid, indexes in proven.items():
        paragraph = paragraphs[pid];groups = parts(paragraph);row = by_id.get(pid)
        nonempty = {i for i,g in enumerate(groups) if ''.join(n.text or '' for n in g).strip()}
        if (nonempty <= indexes and not paragraph.xpath('.//a:blip', namespaces=NS)
                and (row is None or row.get('action') == 'blank') and not (row or {}).get('answer_space_for')):
            replacement = {'paragraph_id':pid,'action':'replace','selectors':[None]*len(groups),
                           'images':[],'answer_space_for':None}
            if row is None: bindings.append(replacement)
            else: row.update(replacement);replacement=row
            by_id[pid]=replacement
    removed = set()
    for pid, paragraph in paragraphs.items():
        if pid not in by_id:
            # Only truly empty paragraphs, without autonumbering or drawings.
            if (any(child.tag != q('pPr') for child in paragraph)
                    or paragraph.find('w:pPr/w:numPr', NS) is not None): continue
            row = {'paragraph_id': pid, 'action':'blank', 'selectors':[], 'images':[], 'answer_space_for':None}
            bindings.append(row);by_id[pid] = row
        row = by_id[pid]
        groups = parts(paragraph)
        from services.reference_layout.native_public_metadata import ANSWER_NOTE, public_figure_caption
        if (row['action']=='replace' and not row['images'] and len(groups)==1
                and (''.join(n.text or '' for n in groups[0]).strip()==ANSWER_NOTE
                     or public_figure_caption(''.join(n.text or '' for n in groups[0]),structure))):
            removed.update(flatten_selectors(row['selectors']))
            row.update(action='blank',selectors=[])
        if row['action']=='replace' and len(row['selectors'])==len(groups):
            for index,group in enumerate(groups):
                if not ''.join(n.text or '' for n in group).strip():
                    removed.update(flatten_selectors([row['selectors'][index]]))
                    row['selectors'][index]=None
        if (row['action'] == 'replace' and not row['selectors'] and groups
                and all(not ''.join(n.text or '' for n in group) for group in groups)):
            row['selectors'] = [None] * len(groups)
    for proof in proofs:
        row = by_id.get(proof['paragraph_id'])
        if row is None or row['action'] != 'replace' or proof['part_index'] >= len(row['selectors']):
            continue  # Full compiler diagnoses unsupported missing/contradictory content.
        old = row['selectors'][proof['part_index']]
        removed.update(flatten_selectors([old]))
        row['selectors'][proof['part_index']] = proof['selector']
    used = {s for row in bindings for s in flatten_selectors(row['selectors'])
            + flatten_selectors([image['selector'] for image in row['images']])}
    removed -= used
    value['component_roles'] = [r for r in value['component_roles'] if r['selector'] not in removed]
    if any(r['selector'] in removed for r in value['asset_semantics']):
        raise ValueError('NATIVE_SCAFFOLDING_IMAGE_CONFLICT')
    # Closing holes left solely by removed system metadata changes atom indices,
    # never ownership, content order, image identity or semantic roles.
    indices = {}
    for selector in used:
        match = re.fullmatch(r'([^/]+/(?:prompt|option/[A-Za-z0-9_-]+))/(\d+)(/.*)?', selector)
        if match: indices.setdefault(match[1], set()).add(int(match[2]))
    original_indices = {}
    for selector in original:
        match = re.fullmatch(r'([^/]+/(?:prompt|option/[A-Za-z0-9_-]+))/(\d+)(/.*)?', selector)
        if match: original_indices.setdefault(match[1], set()).add(int(match[2]))
    maps = {}
    for prefix, old_ids in indices.items():
        before = original_indices.get(prefix, set())
        changed = any(selector.startswith(prefix+'/') for selector in removed)
        contiguous = before == set(range(max(before)+1)) if before else False
        maps[prefix] = ({old:new for new,old in enumerate(sorted(old_ids))}
                        if changed and contiguous else {old:old for old in old_ids})
    def remap(selector):
        if not isinstance(selector,str): return [remap(s) for s in selector] if isinstance(selector,list) else selector
        match = re.fullmatch(r'([^/]+/(?:prompt|option/[A-Za-z0-9_-]+))/(\d+)(/.*)?', selector)
        return f'{match[1]}/{maps[match[1]][int(match[2])]}{match[3] or ""}' if match else selector
    for row in bindings:
        row['selectors'] = [remap(s) for s in row['selectors']]
        for image in row['images']: image['selector'] = remap(image['selector'])
    for key in ('component_roles','asset_semantics'):
        for row in value[key]: row['selector'] = remap(row['selector'])
    return value
