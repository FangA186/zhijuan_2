"""Explicit teacher choices for contradictory source counts; no inferred source facts."""
from copy import deepcopy
import re
from .reference_integrity import assert_reference_integrity
from .reference_contract import reference_contract


def _leaves(items):
    for item in items:
        if item.get('children'):
            yield from _leaves(item['children'])
        else:
            yield item


def prepare_reference_contract(structure, policy='strict'):
    if not isinstance(policy, str) or policy not in {'strict','declared_slots','known_only','layout_only'}:
        raise ValueError('参考题量处理方式无效')
    if policy=='strict':
        assert_reference_integrity(structure)
        if any(not q.get('kind') for s in structure['sections'] for q in _leaves(s['questions'])):
            raise ValueError('参考卷部分题目的题型无法确认，请明确选择按标注题量补齐或保留已确认题量')
        return reference_contract(structure)
    # Neither option permits unread source pages or unresolved visual evidence.
    visual=[i for i in structure.get('unresolved',[]) if re.search(r'images|pages|unreadable',i.get('field',''),re.I)]
    assert_reference_integrity({'unresolved':visual})
    if policy == 'layout_only':
        return []  # Explicit teacher declaration: placeholder labels are not question slots.
    copy=deepcopy(structure)
    inferred=set()
    for section in copy['sections']:
        leaves=list(_leaves(section['questions']))
        missing=[q for q in leaves if not q.get('kind')]
        if missing and policy=='declared_slots':
            count=re.search(r'共\s*(\d+)\s*小题',section['title'])
            peers={(q.get('kind'),q.get('response_format')) for q in leaves if q.get('kind')}
            if not count or int(count[1])!=len(leaves) or len(peers)!=1:
                raise ValueError('无法从原卷标注确定缺题槽位或题型，请先核对参考卷：'+section['title'])
            kind,fmt=next(iter(peers))
            for q in missing:
                q.update(kind=kind,response_format=fmt);inferred.add(q['id'])
    contract=reference_contract(copy)
    number=0
    for section in contract:
        if policy=='known_only':section['questions']=[q for q in section['questions'] if q['kind']]
        for q in section['questions']:
            if q['ref'].split(':',1)[1] in inferred:
                q['source_missing']=True
                q['ref']=q['ref'].replace('reference-question:','planned-question:')
            if policy=='declared_slots':
                number+=1;q['source_number_label']=q['number_label'];q['number_label']=str(number) if q['kind']!='writing' else None
    return contract
