"""Normalize source-proven inline circled choices without changing saved proposals."""
from copy import deepcopy
from services.reference_layout.native_semantics import source_facts
from services.reference_layout.native_selectors import flatten_selectors
from services.reference_layout.native_inline_choices import source_inline_choices,MARK,inline_choice_selectors
from services.reference_layout.native_circled_selectors import source_circled_layout,prompt_composite


def normalize_inline_choices(source,structure,candidate):
    result=deepcopy(candidate);facts=source_facts(source);questions={}
    def visit(q):
        questions[q['id']]=q
        for child in q.get('children',[]):visit(child)
    for section in structure['sections']:
        for q in section['questions']:visit(q)
    all_atoms=[s for row in result['bindings'] for s in flatten_selectors(row['selectors'])
               +flatten_selectors([i['selector'] for i in row['images']])]
    removed=set();new_roles=[]
    for row in result['bindings']:
        parts=facts[row['paragraph_id']]['parts']
        if row['action']=='replace' and len(parts)==1 and len(row['selectors'])>1:
            flat=row['selectors']
            try:
                if inline_choice_selectors(flat):source_inline_choices(parts[0],flat)
                elif prompt_composite(flat):source_circled_layout(parts[0],flat)
                else:continue
            except ValueError:continue
            row['selectors']=[flat]
        if row['action']!='replace' or len(parts)!=len(row['selectors']):continue
        for index,(text,value) in enumerate(zip(parts,row['selectors'],strict=True)):
            atoms=flatten_selectors([value]);owners={s.partition('/')[0] for s in atoms}
            if len(owners)!=1 or not atoms or any('/prompt/' not in s for s in atoms):continue
            owner=next(iter(owners));q=questions.get(owner,{})
            if q.get('kind') not in {'multiple_choice','single_choice'} or q.get('children'):continue
            count=len(MARK.findall(text))
            if not 2<=count<=4:continue
            start=min(int(s.rsplit('/',1)[1]) for s in atoms)
            expected=[f'{owner}/prompt/{n}' for n in range(start,start+len(atoms))]
            if atoms!=expected or any(all_atoms.count(s)!=1 for s in atoms):continue
            selectors=[atoms[0]]+[f'{owner}/option/{letter}/0' for letter in 'ABCD'[:count]]
            if any(s in all_atoms for s in selectors[1:]):continue
            try:source_inline_choices(text,selectors)
            except ValueError:continue
            row['selectors'][index]=selectors;removed.update(atoms)
            new_roles.extend({'selector':s,'role':'question_stem' if i==0 else 'option',
                              'label_owner_id':owner if i==0 else None} for i,s in enumerate(selectors))
    result['component_roles']=[r for r in result['component_roles'] if r['selector'] not in removed]+new_roles
    groups={g['id'] for g in structure.get('material_groups',[])}
    rolemap={r['selector']:r for r in result['component_roles']}
    for row in result['bindings']:
        if len(row['selectors'])!=len(facts[row['paragraph_id']]['parts']):continue
        for text,value in zip(facts[row['paragraph_id']]['parts'],row['selectors'],strict=True):
            if not prompt_composite(value) or len({s.split('/')[0] for s in value})!=1:continue
            if value[0].split('/')[0] not in groups or any(rolemap.get(s,{}).get('role')!='passage' for s in value):continue
            source_circled_layout(text,value)
            for s in value:rolemap[s]['label_owner_id']=None
    return result
