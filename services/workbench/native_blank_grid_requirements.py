"""Source-only writing-grid proof paired with the preceding printed phonetic prompt."""
from io import BytesIO
from zipfile import ZipFile
import posixpath
from lxml import etree as ET
from services.reference_layout.native_model import NS
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_semantics_projection import projection
from services.reference_layout.native_semantics import source_facts
from services.reference_layout.native_selectors import flatten_selectors
from services.reference_layout.native_text_formats import source_text_format
from services.reference_layout.native_blank_grids import prove_blank_grid


def blank_grid_map(native,source):
    projected=projection(native);facts=source_facts(source,version=(native.get('semantic_profile') or {}).get('version',2));result={}
    entries={e['paragraph_id']:e for e in native['manifest']['entries']}
    with ZipFile(BytesIO(source)) as package:
        relations={r.get('Id'):r for r in ET.fromstring(package.read('word/_rels/document.xml.rels'))}
        for pid,entry in entries.items():
            owner=entry.get('answer_space_for')
            if not owner or entry['action']!='replace':continue
            prior=entries.get('xml-p'+str(int(pid[5:])-1))
            if not prior or len(prior['selectors'])!=1:continue
            texts=flatten_selectors(prior['selectors'])
            if len(texts)!=1 or texts[0].split('/')[0]!=owner:continue
            text=facts[prior['paragraph_id']]['parts'][0];format=source_text_format(text)
            if not format or format['kind'] not in {'pinyin_token','pinyin_sequence'}:continue
            for rid,selector in entry['images'].items():
                if not isinstance(selector,str) or selector.split('/')[0]!=owner:continue
                rel=relations.get(rid)
                if rel is None or rel.get('TargetMode'):continue
                path=posixpath.normpath('word/'+rel.get('Target',''))
                if not path.startswith('word/media/'):continue
                proof=prove_blank_grid(package.read(path))
                if not proof:continue
                expected='pinyin_token' if proof['kind']=='hanzi' else 'pinyin_sequence'
                if format['kind']!=expected or (proof['kind']=='pinyin' and format['count']!=proof['columns']):continue
                pair=projected[texts[0]];target=projected[selector]
                if pair[0]!=target[0]:raise ValueError('NATIVE_BLANK_GRID_PAIR_OWNER_CHANGED')
                result[(pid,rid)]={**proof,'target':target,'paired_path':pair[1],
                    'paired_selector':texts[0],'paired_numbering':(native.get('semantic_profile') or {}).get('components',{}).get(texts[0],{}).get('numbering_role')}
    return result


def attach_blank_grids(slot,grids):
    lookup={tuple(p['target']):p for p in grids.values()}
    target=slot.get('material_group_id') if slot.get('kind')=='material_group' else slot.get('template_slot_id')
    for r in slot.get('native_content_requirements',[]):
        proof=lookup.get((target,r['component_path']))
        if proof:r['native_blank_grid']={k:proof[k] for k in ('kind','columns','paired_path')}
    for child in slot.get('child_slots',[]):attach_blank_grids(child,grids)
