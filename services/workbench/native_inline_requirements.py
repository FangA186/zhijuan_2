"""Public placement instructions for numbered gaps already proven by the compiler."""
from services.reference_layout.native_semantics_projection import projection
from services.reference_layout.native_selectors import flatten_selectors


def attach_inline_sequence(slot,native):
    if slot.get('kind')!='material_group': return
    target=slot.get('material_group_id');sem=native['semantic_profile']['components'];projected=projection(native)
    owners={s.split('/')[0] for s,c in sem.items() if c.get('embedded_gap_group')}
    groups={c['embedded_gap_group'] for c in sem.values() if c.get('embedded_gap_group')}
    groups={g for g in groups if native['question_slots'][g]==target}
    if not groups:return
    children={c.get('template_slot_id'):c for c in slot.get('child_slots',[])}
    sequence=[];fragments=set()
    for entry in sorted(native['manifest']['entries'],key=lambda e:int(e['paragraph_id'][5:])):
        for value in entry['selectors']:
            atoms=flatten_selectors([value])
            inline=any(sem.get(s,{}).get('embedded_gap_group') in groups for s in atoms)
            for atom in atoms:
                if atom not in projected:continue
                owner,path=projected[atom]
                if owner!=target and owner not in children:continue
                row={'owner_slot':owner,'component_path':path,'role':sem[atom]['role']}
                if sem[atom].get('printed_gap_number'):row['printed_number']=sem[atom]['printed_gap_number']
                sequence.append(row)
                if inline and owner==target:fragments.add(path)
    for r in slot.get('native_content_requirements',[]):
        if r['component_path'] in fragments:r['inline_fragment']=True
    slot['native_inline_sequence']=sequence


def allow_major_text_variation(slot):
    """Source string length is not the physical capacity of a reflowable Word run."""
    from math import ceil
    for item in slot.get('native_content_requirements',[]):
        count=item.get('max_characters')
        if (item.get('type')=='text' and type(count) is int and not item.get('native_text_frame')
                and item.get('role') not in {'response_blank','rating'}
                and not (item.get('inline_fragment') and count<=4)):
            item['max_characters']=min(20000,max(ceil(count*1.2),count+8))
    for child in slot.get('child_slots',[]):allow_major_text_variation(child)
