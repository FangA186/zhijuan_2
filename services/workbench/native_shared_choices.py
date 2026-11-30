"""Source-proven circled word banks shared by picture-choice leaves."""
from services.reference_layout.native_circled_selectors import source_circled_layout,prompt_composite,CIRCLES
from services.reference_layout.native_semantics import source_facts
from services.reference_layout.native_semantics_projection import projection


def shared_choice_banks(native,source,structure):
    if not (native.get('semantic_profile') or {}).get('components') or not structure.get('material_groups'):return {}
    facts=source_facts(source,version=(native.get('semantic_profile') or {}).get('version',2))
    profile=native.get('semantic_profile') or {};sem=profile.get('components') or {};projected=projection(native)
    questions={}
    def visit(q):
        questions[q['id']]=q
        for c in q.get('children',[]):visit(c)
    for section in structure['sections']:
        for q in section['questions']:visit(q)
    def leaves(q):return set().union(*(leaves(c) for c in q['children'])) if q.get('children') else {q['id']}
    groups={g['id']:set().union(*(leaves(questions[q]) for q in g['question_ids'])) for g in structure.get('material_groups',[])}
    result={}
    for entry in native['manifest']['entries']:
        for index,value in enumerate(entry['selectors']):
            if not prompt_composite(value) or len({s.split('/')[0] for s in value})!=1:continue
            owner=value[0].split('/')[0]
            if owner not in groups or not 2<=len(value)<=10:continue
            if any(sem.get(s,{}).get('role')!='passage' or sem[s].get('label_owner_id') is not None for s in value):continue
            layout=source_circled_layout(facts[entry['paragraph_id']]['parts'][index],value)
            labels=[seg['prefix'].strip() for seg in layout]
            if labels!=list(CIRCLES[:len(value)]):continue
            members=groups[owner]
            if any(questions[q].get('kind') not in {'multiple_choice','single_choice'} for q in members):continue
            valid=True
            for q in members:
                components=[(s,item) for s,item in sem.items() if s.split('/')[0]==q]
                if (not any(item['role']=='diagram' for s,item in components)
                        or not any(item['role']=='response_blank' for s,item in components)
                        or any('/option/' in s or item['role'] not in {'diagram','response_blank','question_heading'} for s,item in components)):
                    valid=False;break
            if not valid:continue
            targets=[projected[s] for s in value];target=native['question_slots'][owner]
            if any(t!=target or not p.startswith('prompt/') for t,p in targets):raise ValueError('NATIVE_SHARED_BANK_PROJECTION_INVALID')
            if target in result:raise ValueError('NATIVE_SHARED_BANK_AMBIGUOUS')
            result[target]={'component_paths':[p for t,p in targets],
                'option_ids':list('ABCDEFGHIJ'[:len(value)]),'source_labels':labels,
                'member_slots':sorted(native['question_slots'][q] for q in members),'source_owners':sorted(members)}
    from .native_letter_banks import letter_banks
    for key,value in letter_banks(native,source,structure,facts,projected).items():
        if key in result:raise ValueError('NATIVE_SHARED_BANK_AMBIGUOUS')
        result[key]=value
    return result


def attach_shared_choice_bank(slot,native,source,structure):
    if 'shared_choice_bank' in slot:raise ValueError('NATIVE_SHARED_BANK_MUST_BE_SOURCE_DERIVED')
    banks=shared_choice_banks(native,source,structure);bank=banks.get(slot.get('material_group_id'))
    if bank is None:return
    children=slot.get('child_slots',[])
    if slot.get('kind')!='material_group' or sorted(c.get('template_slot_id') for c in children)!=bank['member_slots']:
        raise ValueError('NATIVE_SHARED_BANK_CHILDREN_CHANGED')
    slot['shared_choice_bank']={k:bank[k] for k in ('component_paths','option_ids','source_labels')}
