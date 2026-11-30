"""Narrow student JSON to frozen identities and native component capacities.

Array position and semantic correctness remain backend checks. This schema
prevents extra blocks/options and bounds text before the model emits it.
"""
from copy import deepcopy


def _variant(choices, field, value):
    return next(deepcopy(item) for item in choices
                if value in item.get('properties',{}).get(field,{}).get('enum',[]))


def _union(items):
    unique=[]
    for item in items:
        if item not in unique:unique.append(item)
    return unique[0] if len(unique)==1 else {'anyOf':unique}


def _blocks(base, skeleton, requirements):
    variants=base['$defs']['Block']['anyOf'];schemas=[]
    for index, block in enumerate(skeleton):
        req=[r for r in requirements if int(r['component_path'].split('/')[1 if r['component_path'].startswith('prompt/') else 2])==index]
        kind=block['type'];item=_variant(variants,'type',kind)
        limits=[r['max_characters'] for r in req if type(r.get('max_characters')) is int]
        if kind=='text' and limits:item['properties']['text']['maxLength']=max(limits)
        if kind=='diagram':
            spec=block['spec'];item['properties']['spec']=_variant(item['properties']['spec']['anyOf'],'kind',spec['kind'])
            fields=item['properties']['spec']['properties']
            for key in ('kind','family','width','height','panel_count','blank_count'):
                if key in spec and key in fields:fields[key]['enum']=[spec[key]]
            if spec['kind']=='pinyin':
                fields['syllables'].update(minItems=len(spec['syllables']),maxItems=len(spec['syllables']))
            if spec['kind']=='mind_map':
                fields['nodes'].update(minItems=len(spec['nodes']),maxItems=len(spec['nodes']))
                fields['edges'].update(minItems=len(spec['edges']),maxItems=len(spec['edges']))
        if kind=='table':
            headers,rows=item['properties']['headers'],item['properties']['rows']
            headers.update(minItems=len(block['headers']),maxItems=len(block['headers']))
            rows.update(minItems=len(block['rows']),maxItems=len(block['rows']))
            widths=[len(row) for row in block['rows']]
            if widths:rows['items'].update(minItems=min(widths),maxItems=max(widths))
            if limits:
                headers['items']['maxLength']=max(limits);rows['items']['items']['maxLength']=max(limits)
        schemas.append(item)
    return {'type':'array','minItems':len(skeleton),'maxItems':len(skeleton),
            'items':_union(schemas) if schemas else deepcopy(base['$defs']['Block'])}


def _question(base, skeleton, slot):
    source=_variant(base['$defs']['Question']['anyOf'],'kind',skeleton['kind'])
    source['properties']={key:value for key,value in source['properties'].items() if key in skeleton}
    source['required']=list(source['properties'])
    props=source['properties']
    for key,value in skeleton.items():
        if key not in props or key in {'prompt','options','children'}:continue
        if isinstance(value,(str,int)) and not isinstance(value,bool):props[key]['enum']=[value]
        elif isinstance(value,list):
            props[key].update(minItems=len(value),maxItems=len(value))
            if value:props[key]['items']['enum']=value
    req=slot.get('native_content_requirements') or []
    prompts=[r for r in req if r['component_path'].startswith('prompt/')]
    if prompts:props['prompt']=_blocks(base,skeleton['prompt'],prompts)
    options=[]
    for option in skeleton.get('options',[]):
        item=deepcopy(props['options']['items'])
        item['properties']['id']['enum']=[option['id']]
        required=[r for r in req if r['component_path'].startswith('option/'+option['id']+'/')]
        if required:item['properties']['content']=_blocks(base,option['content'],required)
        options.append(item)
    props['options'].update(minItems=len(options),maxItems=len(options))
    if options:props['options']['items']=_union(options)
    children=skeleton.get('children') or [];child_slots=slot.get('child_slots') or []
    if len(children)!=len(child_slots):raise ValueError('NATIVE_STUDENT_CHILD_SCOPE_MISMATCH')
    props['children'].update(minItems=len(children),maxItems=len(children))
    if children:props['children']['items']=_union([_question(base,child,child_slot) for child,child_slot in zip(children,child_slots)])
    return source


def native_student_schema(base, context):
    slot=context.get('slot');skeleton=(context.get('output_skeleton') or {}).get('public')
    if not isinstance(slot,dict) or not isinstance(skeleton,dict):raise ValueError('NATIVE_STUDENT_SCOPE_MISSING')
    result=deepcopy(base)
    result['properties']['public']=_question(base,skeleton,slot)
    return result
