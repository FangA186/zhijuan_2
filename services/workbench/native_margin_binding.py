"""Move only independently proved public margin occurrences out of question atoms."""
from copy import deepcopy
import re
from services.reference_layout.native_selectors import flatten_selectors
from .native_public_margins import public_margin_images


def normalize_public_margins(source,candidate):
    value=deepcopy(candidate);proofs={(p['paragraph_id'],p['relationship_id']):p for p in public_margin_images(source)}
    removed=set()
    original=[s for e in value['bindings'] for s in flatten_selectors(e['selectors'])
        +flatten_selectors([i['selector'] for i in e['images']])]
    for entry in value['bindings']:
        for image in entry['images']:
            proof=proofs.get((entry['paragraph_id'],image['relationship_id']))
            if not proof:continue
            removed.update(flatten_selectors([image['selector']]))
            image['selector']=proof['selector']
    if not removed:return value
    current=[s for e in value['bindings'] for s in flatten_selectors(e['selectors'])
        +flatten_selectors([i['selector'] for i in e['images']])]
    if removed & set(current):raise ValueError('NATIVE_PUBLIC_MARGIN_SELECTOR_REUSED')
    for key in ('component_roles','asset_semantics'):value[key]=[r for r in value[key] if r['selector'] not in removed]
    maps={}
    for old in removed:
        if old.startswith('context/'):continue
        prefix=old.rsplit('/',1)[0]
        before=[int(s.rsplit('/',1)[1]) for s in original if re.fullmatch(re.escape(prefix)+r'/\d+',s)]
        after=sorted(int(s.rsplit('/',1)[1]) for s in current if re.fullmatch(re.escape(prefix)+r'/\d+',s))
        if sorted(before)!=list(range(len(before))):raise ValueError('NATIVE_PUBLIC_MARGIN_SOURCE_INDICES_INVALID')
        maps.update({prefix+'/'+str(n):prefix+'/'+str(i) for i,n in enumerate(after)})
    def mapped(s):return [mapped(a) for a in s] if isinstance(s,list) else maps.get(s,s)
    for entry in value['bindings']:
        entry['selectors']=[mapped(s) for s in entry['selectors']]
        for image in entry['images']:image['selector']=mapped(image['selector'])
    for key in ('component_roles','asset_semantics'):
        for row in value[key]:row['selector']=mapped(row['selector'])
    return value
