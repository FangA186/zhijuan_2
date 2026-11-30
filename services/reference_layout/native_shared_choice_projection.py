"""Deduplicate only exact public copies of one source-proven shared choice bank."""
from copy import deepcopy
import re
from .native_circled_selectors import CIRCLES
from .native_numbering_roles import check_generated_numbering


def validate_bank_contract(bank):
    if not isinstance(bank,dict) or set(bank)!={'component_paths','option_ids','source_labels'}:raise ValueError('NATIVE_SHARED_BANK_CONTRACT_INVALID')
    paths=bank['component_paths'];ids=bank['option_ids'];labels=bank['source_labels']
    if (not isinstance(paths,list) or not 2<=len(paths)<=10 or len(set(paths))!=len(paths)
            or any(not isinstance(p,str) or not re.fullmatch(r'prompt/\d{1,2}',p) for p in paths)
            or ids!=list('ABCDEFGHIJ'[:len(paths)]) or labels not in (list(CIRCLES[:len(paths)]),ids)):
        raise ValueError('NATIVE_SHARED_BANK_CONTRACT_INVALID')
    return deepcopy(bank)


def consumed_shared_options(public,bank):
    bank=validate_bank_contract(bank)
    if public.get('kind')!='material_group' or not public.get('children'):raise ValueError('NATIVE_SHARED_BANK_GROUP_REQUIRED')
    values=[]
    for path,label in zip(bank['component_paths'],bank['source_labels'],strict=True):
        try:block=public['prompt'][int(path.split('/')[1])]
        except (IndexError,KeyError,TypeError) as e:raise ValueError('NATIVE_SHARED_BANK_SOURCE_MISSING') from e
        if block.get('type')!='text':raise ValueError('NATIVE_SHARED_BANK_TEXT_REQUIRED')
        if label in CIRCLES:
            role={'role':'circled','identity':['circled',str(CIRCLES.index(label)+1)],'source_prefix':label,'label_owner_id':'bank'}
            values.append(check_generated_numbering(block['text'],role).strip())
        else:
            value=block['text'].strip(); prefix=re.match(r'^([A-J])[.．、]\s*',value)
            if prefix and prefix[1]!=label:raise ValueError('NATIVE_SHARED_BANK_LABEL_MISMATCH')
            values.append(value[prefix.end():] if prefix else value)
    if any(not v for v in values) or len(set(values))!=len(values):raise ValueError('NATIVE_SHARED_BANK_CHOICES_AMBIGUOUS')
    consumed=[]
    for child in public['children']:
        if child.get('children') or child.get('kind') not in {'multiple_choice','single_choice'}:raise ValueError('NATIVE_SHARED_BANK_CHILD_INVALID')
        options=child.get('options',[])
        if [o.get('id') for o in options]!=bank['option_ids']:raise ValueError('NATIVE_SHARED_BANK_OPTIONS_MISMATCH')
        for option,value in zip(options,values,strict=True):
            blocks=option.get('content',[])
            if len(blocks)!=1 or blocks[0].get('type')!='text' or blocks[0].get('text','').strip()!=value:
                raise ValueError('NATIVE_SHARED_BANK_OPTIONS_MISMATCH')
            consumed.append(f"{child['local_id']}/option/{option['id']}/0")
    return consumed


def shape_projection(public,slot):
    bank=slot.get('shared_choice_bank')
    if bank is None:return public
    consumed_shared_options(public,bank)
    result=deepcopy(public)
    for child in result['children']:child['options']=[]
    return result


def compose_shared_choice_atoms(questions,atoms,contracts):
    result=deepcopy(atoms);records=[]
    for question in questions:
        bank=contracts.get(question['local_id']) if contracts else None
        if bank is None:continue
        consumed=consumed_shared_options(question,bank)
        for key in consumed:
            if key not in result or result[key][0]!='text':raise ValueError('NATIVE_SHARED_BANK_ATOM_MISSING')
            del result[key]
        records.append({'group':question['local_id'],'bank_paths':bank['component_paths'],
            'consumed_exact_duplicate_options':consumed,'all_public_option_values_preserved':True})
    if contracts and set(contracts)!={r['group'] for r in records}:raise ValueError('NATIVE_SHARED_BANK_GROUP_COVERAGE')
    return result,records
