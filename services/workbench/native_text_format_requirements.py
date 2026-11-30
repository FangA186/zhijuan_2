"""Attach source-proven phonetic/character format constraints after frozen projection."""
from services.reference_layout.native_semantics import source_facts
from services.reference_layout.native_semantics_projection import projection
from services.reference_layout.native_circled_selectors import source_circled_layout,PREFIX
from services.reference_layout.native_selectors import flatten_selectors
from services.reference_layout.native_text_formats import source_text_format


def format_map(native,source):
    facts=source_facts(source,version=(native.get('semantic_profile') or {}).get('version',2));projected=projection(native);result={}
    for entry in native['manifest']['entries']:
        for i,value in enumerate(entry['selectors']):
            if i>=len(facts[entry['paragraph_id']]['parts']):continue
            raw=facts[entry['paragraph_id']]['parts'][i]
            segments=source_circled_layout(raw,value)
            for n,selector in enumerate(flatten_selectors([value])):
                if selector.startswith('context/') or '/option/' in selector:continue
                text=segments[n]['source'] if segments else raw
                if segments:text=PREFIX.sub('',text).strip()
                found=source_text_format(text)
                if found:result[projected[selector]]=found
    return result


def attach_text_formats(slot,formats):
    target=slot.get('material_group_id') if slot.get('kind')=='material_group' else slot.get('template_slot_id')
    for item in slot.get('native_content_requirements',[]):
        value=formats.get((target,item['component_path']))
        if item['type']=='text' and value:item['native_text_format']=dict(value)
    for child in slot.get('child_slots',[]):attach_text_formats(child,formats)
