"""Map a printed composite parent's common content to its declared material group.

Only exact source-numbered parents with unchanged child membership qualify. No
new source atom or question is invented; complete binding checks still run.
"""
from copy import deepcopy
import re
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_model import parts, part_boundary_images
from services.reference_layout.native_selectors import flatten_selectors
from services.reference_layout.native_numbering_roles import compile_numbering_role


def normalize_parent_material(source, structure, candidate):
    value=deepcopy(candidate);questions={}
    def visit(q):
        questions[q['id']]=q
        for child in q.get('children',[]):visit(child)
    for section in structure['sections']:
        for question in section['questions']:visit(question)
    groups={g['id']:set(g['question_ids']) for g in structure.get('material_groups',[])}
    _,paragraphs=source_tree(source);roles={r['selector']:r for r in value['component_roles']}
    atoms=[]
    for row in value['bindings']:
        paragraph=paragraphs.get(row['paragraph_id'])
        if paragraph is None:continue
        text_parts=parts(paragraph);order=int(row['paragraph_id'][5:])
        for index,selector in enumerate(row['selectors']):
            text=''.join(n.text or '' for n in text_parts[index]) if index<len(text_parts) else ''
            for atom in flatten_selectors([selector]):atoms.append((atom,order,index*2,'text',text))
        boundaries={rid:index for index,rids in part_boundary_images(paragraph).items() for rid in rids}
        for image in row['images']:
            for atom in flatten_selectors([image['selector']]):atoms.append((atom,order,boundaries.get(image['relationship_id'],0)*2+1,'asset',''))
    moves={}
    for parent in questions.values():
        children=parent.get('children') or [];group=parent.get('material_group_id')
        def leaves(node):
            return set().union(*(leaves(c) for c in node['children'])) if node.get('children') else {node['id']}
        if (not children or groups.get(group) not in ({parent['id']},leaves(parent),leaves(parent)|{parent['id']})
                or not re.fullmatch(r'\d{1,3}',str(parent.get('number_label')))):continue
        owned=[a for a in atoms if a[0].split('/')[0]==parent['id']]
        if not owned or any(not re.fullmatch(r'[^/]+/prompt/\d+',a[0]) for a in owned):continue
        numbered=[a for a in owned if a[3]=='text' and (roles.get(a[0]) or {}).get('label_owner_id')==parent['id']
                  and compile_numbering_role(a[4],parent['id'],questions)]
        if len(numbered)!=1:continue
        moves[parent['id']]=group
    if not moves:return value
    affected=set(moves.values());mapping={};moved_text=set()
    for group in affected:
        selected=[a for a in atoms if a[0].split('/')[0]==group or moves.get(a[0].split('/')[0])==group]
        if any(not re.fullmatch(r'[^/]+/prompt/\d+',a[0]) for a in selected):continue
        for index,atom in enumerate(sorted(selected,key=lambda a:(a[1],a[2]))):
            mapping[atom[0]]=f'{group}/prompt/{index}'
            if atom[0].split('/')[0] in moves and atom[3]=='text':moved_text.add(atom[0])
    def mapped(value):
        return [mapped(v) for v in value] if isinstance(value,list) else mapping.get(value,value)
    for row in value['bindings']:
        row['selectors']=[mapped(s) for s in row['selectors']]
        for image in row['images']:image['selector']=mapped(image['selector'])
    for row in value['component_roles']:
        old=row['selector'];row['selector']=mapped(old)
        if old in moved_text:row['role']='passage'
    for row in value['asset_semantics']:row['selector']=mapped(row['selector'])
    return value
