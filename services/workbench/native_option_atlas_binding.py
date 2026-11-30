"""Replace one source-proven four-choice atlas by four explicit option bindings."""
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_selectors import flatten_selectors


def choice_atlas_ids(structure, candidate):
    questions={}
    def visit(q):
        questions[q['id']]=q
        for child in q.get('children',[]):visit(child)
    for section in structure['sections']:
        for question in section['questions']:visit(question)
    semantics={s['selector']:s for s in candidate['asset_semantics']}
    present={s.split('/')[0] for row in candidate['bindings'] for s in flatten_selectors(row['selectors'])
             +flatten_selectors([i['selector'] for i in row['images']]) if '/option/' in s}
    selected=set()
    for row in candidate['bindings']:
        for image in row['images']:
            selector=image['selector']
            if isinstance(selector,list):continue
            owner=selector.split('/')[0];q=questions.get(owner,{})
            sem=semantics.get(selector,{})
            if (q.get('kind') in {'single_choice','multiple_choice'} and not q.get('children') and owner not in present
                    and sem.get('diagram_kind')=='scientific' and sem.get('diagram_shape',{}).get('panel_count')==4
                    and '/prompt/' in selector):selected.add(image['relationship_id'])
    return selected


def prepare_candidate_atlases(bundle, structure, candidate, normalization):
    from .native_template_workflow import native_source
    from .native_source_scaffolding import normalize_scaffolding
    from services.reference_layout.native_image_groups import group_parts
    source=native_source(bundle,normalization=normalization)
    value=normalize_scaffolding(source,structure,candidate)
    from .native_parent_material import normalize_parent_material
    value=normalize_parent_material(source,structure,value)
    selected=choice_atlas_ids(structure,value);_,paragraphs=source_tree(source)
    semantics={row['selector']:row for row in value['asset_semantics']}
    removed=set();roles=[];assets=[]
    for row in value['bindings']:
        for image in row['images']:
            if image['relationship_id'] not in selected:continue
            old=image['selector'];owner=old.split('/')[0]
            selectors=[f'{owner}/option/{letter}/0' for letter in 'ABCD']
            tiles=group_parts(source,paragraphs[row['paragraph_id']],image['relationship_id'],selectors)
            image['selector']=selectors;removed.add(old)
            for tile in tiles:
                roles.append({'selector':tile['selector'],'role':'diagram','label_owner_id':None})
                assets.append({'selector':tile['selector'],'diagram_kind':'scientific',
                    'diagram_shape':{**semantics[old]['diagram_shape'],'panel_count':1,'aspect_ratio':tile['aspect_ratio']}})
    value['component_roles']=[r for r in value['component_roles'] if r['selector'] not in removed]+roles
    value['asset_semantics']=[r for r in value['asset_semantics'] if r['selector'] not in removed]+assets
    return value,normalization
