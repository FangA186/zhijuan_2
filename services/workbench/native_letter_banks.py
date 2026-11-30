"""Prove a finite shared A-J bank for source-numbered gaps in its own passage."""
import re
from services.reference_layout.native_selectors import flatten_selectors


def letter_banks(native, source, structure, facts, projected):
    sem=native['semantic_profile']['components'];result={}
    questions={q['id']:q for s in structure['sections'] for q in s['questions'] if not q.get('children')}
    for group in structure.get('material_groups',[]):
        owner=group['id'];members=set(group['question_ids'])
        from .native_initial_choices import is_choice_leaf
        if any(q not in questions or not is_choice_leaf(questions[q]) for q in members):continue
        children=[item for selector,item in sem.items() if selector.split('/')[0] in members]
        if not children or any(item.get('embedded_gap_group')!=owner for item in children):continue
        if len(children)!=len(members):raise ValueError('NATIVE_SHARED_LETTER_GAP_COVERAGE')
        found=[]
        for row in native['manifest']['entries']:
            for index,selector in enumerate(row['selectors']):
                if not isinstance(selector,str) or selector.split('/')[0]!=owner:continue
                text=facts[row['paragraph_id']]['parts'][index]
                match=re.match(r'^\s*([A-J])[.．、]\s*\S',text)
                if match:found.append((selector,match[1]))
        if not 2<=len(found)<=10 or [label for _,label in found]!=list('ABCDEFGHIJ'[:len(found)]):continue
        target=native['question_slots'][owner]
        paths=[projected[s] for s,_ in found]
        if any(t!=target for t,_ in paths):raise ValueError('NATIVE_SHARED_LETTER_PROJECTION')
        result[target]={'component_paths':[p for _,p in paths],'option_ids':[label for _,label in found],
                        'source_labels':[label for _,label in found],
                        'member_slots':sorted(native['question_slots'][q] for q in members),'source_owners':sorted(members)}
    return result


def restore_letter_label(text, generated):
    source=re.match(r'^(\s*([A-J])[.．、]\s*)\S',text)
    if not source:return generated
    present=re.match(r'^\s*([A-J])[.．、]\s*',generated)
    if present and present[1]!=source[2]:raise ValueError('NATIVE_SHARED_BANK_LABEL_MISMATCH')
    return source[1]+(generated[present.end():] if present else generated)
