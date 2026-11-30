"""Split AI-owned passage atoms only at unique source-numbered response gaps."""
from copy import deepcopy
from collections import Counter
from services.reference_layout.native_semantics import source_facts
from services.reference_layout.native_embedded_gaps import split_gaps
from services.reference_layout.native_selectors import flatten_selectors


def normalize_embedded_gaps(source, structure, candidate):
    value = deepcopy(candidate)
    questions = {q['id']:q for s in structure['sections'] for q in s['questions'] if not q.get('children')}
    groups = {g['id']:g['question_ids'] for g in structure.get('material_groups', [])}
    facts = source_facts(source)
    roles = {r['selector']:r for r in value['component_roles']}
    counts = Counter(); planned = []
    for row in value['bindings']:
        for index, selector in enumerate(row['selectors']):
            if not isinstance(selector, str) or '/prompt/' not in selector: continue
            group = selector.split('/')[0]
            if group not in groups: continue
            segments = split_gaps(facts[row['paragraph_id']]['parts'][index])
            if not segments or len(segments)>10: continue
            numbered = {str(questions[q].get('number_label')):q for q in groups[group] if q in questions}
            if len(numbered)!=len(groups[group]): continue
            if any(s['number'] not in numbered for s in segments if s['number']): continue
            for s in segments:
                if s['number']: counts[(group, s['number'])] += 1
            planned.append((row, index, selector, group, segments, numbered))
    affected=set(); serial=1000
    for row,index,old,group,segments,numbered in planned:
        observed = {number for owner,number in counts if owner == group}
        if observed != set(numbered): continue  # Incidental numbers are not a complete gap set.
        if any(counts[(group,s['number'])]!=1 for s in segments if s['number']):
            raise ValueError('NATIVE_EMBEDDED_GAP_SOURCE_AMBIGUOUS')
        previous = roles.pop(old)
        selectors=[];affected.add(group)
        for seg in segments:
            owner = numbered[seg['number']] if seg['number'] else group
            serial += 1; selector=f'{owner}/prompt/{serial}';selectors.append(selector);affected.add(owner)
            roles[selector]={'selector':selector, 'role':'response_blank' if seg['number'] else previous['role'],
                             'label_owner_id':None if seg['number'] else previous.get('label_owner_id')}
        row['selectors'][index]=selectors
    mapping={};numbers=Counter()
    def atoms_in(v):
        if isinstance(v,list): return [a for x in v for a in atoms_in(x)]
        return [v] if isinstance(v,str) else []
    for row in sorted(value['bindings'],key=lambda r:int(r['paragraph_id'][5:])):
        atoms=atoms_in(row['selectors']) + [a for i in row['images'] for a in atoms_in(i['selector'])]
        for atom in atoms:
            owner,_,path=atom.partition('/')
            if owner in affected and path.startswith('prompt/') and atom not in mapping:
                mapping[atom]=f'{owner}/prompt/{numbers[owner]}';numbers[owner]+=1
    def remap(v):return [remap(s) for s in v] if isinstance(v,list) else mapping.get(v,v)
    for row in value['bindings']:
        row['selectors']=[remap(s) for s in row['selectors']]
        for image in row['images']:image['selector']=remap(image['selector'])
    value['component_roles']=[{**r,'selector':remap(s)} for s,r in roles.items()]
    for r in value['asset_semantics']:r['selector']=remap(r['selector'])
    return value
