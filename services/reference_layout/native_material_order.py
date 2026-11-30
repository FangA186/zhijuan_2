"""Shared-material order proven from frozen composite ancestry, not label guesses."""


def validate_material_order(compiled, groups, questions, descendants, *, include_leaf_components=False):
    for group, owners in groups.items():
        material=[item['source_order'] for selector,item in compiled.items() if selector.split('/')[0]==group]
        if not material: raise ValueError('NATIVE_SEMANTIC_MATERIAL_ORDER_INVALID')
        group_leaves=set().union(*(descendants.get(owner,{owner}) for owner in owners))
        dependents={owner for owner,leaves in descendants.items() if leaves & group_leaves} | owners
        child=[]
        for selector,item in compiled.items():
            owner=selector.split('/')[0]
            if item.get('embedded_gap_group') == group: continue
            if (include_leaf_components and owner in group_leaves and not questions.get(owner,{}).get('children')
                    and item['role'] in {'diagram','table_cell','response_blank','rating','option'}):
                child.append(item['source_order'])
                continue
            if owner not in dependents or item['role'] not in {'question_stem','question_heading'}:
                continue
            common_heading=(len(group_leaves)>=2 and bool(questions.get(owner,{}).get('children'))
                and group_leaves <= descendants.get(owner,set()) and item['role']=='question_heading'
                and item.get('label_owner_id') in {None,owner})
            if common_heading:
                if item['source_order']>=min(material):
                    raise ValueError('NATIVE_SEMANTIC_GROUP_HEADING_ORDER_INVALID')
            else:
                child.append(item['source_order'])
        embedded = [item for selector,item in compiled.items() if selector.split('/')[0] in group_leaves]
        in_passage = embedded and all(item.get('embedded_gap_group') == group and item['role'] == 'response_blank' for item in embedded)
        if not material or (not child and not in_passage):
            raise ValueError('NATIVE_SEMANTIC_MATERIAL_ORDER_INVALID')
        if child and max(material)>=min(child) and not parent_scoped_diagrams(compiled,group,owners,questions,descendants,child):
            raise ValueError('NATIVE_SEMANTIC_MATERIAL_ORDER_INVALID')


def parent_scoped_diagrams(compiled, group, owners, questions, descendants, child):
    """A common figure may follow subquestions inside its printed parent region.

The numbered shared stem must precede the children; no figure can cross the next
source-proven main-question anchor. Text-material order is never waived.
"""
    import re
    parents=[owner for owner,q in questions.items() if q.get('children')
        and owners in ({owner},descendants.get(owner),descendants.get(owner,set())|{owner})]
    if len(parents)!=1:return False
    parent=parents[0];question=questions[parent]
    if not question.get('children') or not re.fullmatch(r'\d{1,3}',str(question.get('number_label',''))):return False
    material=[item for selector,item in compiled.items() if selector.split('/')[0]==group]
    text=[item for item in material if item['role']!='diagram']
    headings=[item for item in text if item.get('label_owner_id')==parent and item.get('numbering_role')]
    if len(headings)!=1 or not text or max(item['source_order'] for item in text)>=min(child):return False
    start=headings[0]['source_order']
    boundaries=[item['source_order'] for item in compiled.values()
        if item.get('label_owner_id') not in {None,parent}
        and re.fullmatch(r'\d{1,3}',str(questions.get(item.get('label_owner_id'),{}).get('number_label','')))
        and item.get('numbering_role') and item['source_order']>start]
    end=min(boundaries) if boundaries else float('inf')
    return all(start<=item['source_order']<end for item in material) and all(start<order<end for order in child)
