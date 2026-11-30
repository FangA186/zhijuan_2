"""Bounded source-ID diagnostics for rejected initial binding; never repair/adopt output."""
from copy import deepcopy
import re
from services.reference_layout.native_manifest import digest, native_source_inventory, source_tree
from services.reference_layout.native_semantics import source_facts, question_slots_v2, compile_profile
from services.reference_layout.native_selectors import selector_atoms, flatten_selectors, validate_source_selector, LABEL
from .native_proposal import internal_proposal
from services.reference_layout.native_printed_labels import MAIN, identity

PATH = re.compile(r'([^/]+)/((?:prompt/\d+|option/[A-Za-z0-9_-]{1,64}/\d+)(?:/header/\d+|/cell/\d+/\d+)?)\Z')
CODE = re.compile(r'NATIVE_[A-Z0-9_]+\Z')
CIRCLES = '①②③④⑤⑥⑦⑧⑨⑩'


def binding_diagnostics(source, structure, candidate, *, limit=60):
    """Pure inspection. Returned hints contain no source sentences or model prose."""
    from .native_prelude_facts import source_prelude_parts
    from .native_virtual_groups import covered_range_parents
    context_parts = {(p['paragraph_id'], p['part_index']) for p in source_prelude_parts(source, structure)}
    failures=[]; limit=min(100,max(1,int(limit)))
    facts=source_facts(source); inventory=native_source_inventory(source)
    _,source_paragraphs=source_tree(source)
    owners=question_slots_v2(structure); valid_owners=set(owners)
    question_map={}
    def collect(question):
        question_map[question['id']]=question
        for child in question.get('children',[]):collect(child)
    for section in structure['sections']:
        for question in section['questions']:collect(question)
    proposal=internal_proposal(deepcopy(candidate))
    bindings=proposal['bindings']; roles=candidate.get('component_roles',[])
    rolemap={item['selector']:item for item in roles}; expected=set(); seen=set(); locations={}; paths={}
    def emit(code, pid=None, index=None, **safe):
        failures.append({'code':code,**({'paragraph_id':pid} if pid in facts else {}),
            **({'part_index':index} if index is not None else {}),**safe})
    if len(rolemap)!=len(roles):emit('NATIVE_SEMANTIC_ROLE_DUPLICATE')
    inventory_by_pid={row['paragraph_id']:row for row in inventory['paragraphs']}
    mirrors={row['paragraph_id'] for row in inventory['paragraphs'] if row.get('mirror_of')}
    by_pid={entry['paragraph_id']:entry for entry in bindings}
    changed_parts={pid for pid,entry in by_pid.items() if pid in facts and entry.get('action')=='replace'
        and pid not in mirrors and len(entry['selectors'])!=len(facts[pid]['parts'])}
    if len(by_pid)!=len(bindings):emit('NATIVE_SOURCE_ANCHOR_DUPLICATE')
    if set(by_pid)!=set(facts):emit('NATIVE_SOURCE_ANCHOR_COVERAGE',missing_paragraph_ids=sorted(set(facts)-set(by_pid))[:100])
    def inspect(atom,pid,index,image=None,group=None):
        if atom in seen:emit('NATIVE_SELECTOR_DUPLICATE',pid,index)
        seen.add(atom);locations[atom]=(pid,index)
        if atom.startswith('context/'):return
        expected.add(atom);match=PATH.fullmatch(atom)
        if not match or match[1] not in valid_owners:
            emit('NATIVE_SELECTOR_OWNER_OR_PATH_INVALID',pid,index);return
        owner,path=match.groups(); pieces=path.split('/');offset=1 if pieces[0]=='prompt' else 2
        if len(pieces[offset])>2:
            emit('NATIVE_PUBLIC_BLOCK_INDEX_OUT_OF_RANGE',pid,index,allowed_owner=owner);return
        block=int(pieces[offset])
        if block>=100:emit('NATIVE_PUBLIC_BLOCK_INDEX_OUT_OF_RANGE',pid,index,allowed_owner=owner);return
        prefix='/'.join(pieces[:offset]);paths.setdefault((owner,prefix),set()).add(block)
        role=rolemap.get(atom)
        if role is None:emit('NATIVE_SEMANTIC_ROLE_MISSING',pid,index,selector=atom);return
        if pid in changed_parts:return  # Old part indexes no longer identify the same source segment.
        isolated=deepcopy(by_pid[pid]);isolated['selectors']=[None]*len(isolated['selectors']);isolated['images']={}
        if image:isolated['images']={image:atom}
        else:isolated['selectors'][index]=group or atom
        isolated_roles=[rolemap[s] for s in group if s in rolemap] if group else [role]
        try:compile_profile(source,structure,{'entries':[isolated]},isolated_roles)
        except ValueError as exc:
            code=str(exc)
            if code!='NATIVE_SEMANTIC_MATERIAL_ORDER_INVALID':
                raw=facts[pid]['parts'][index] if index is not None else ''
                label=str(question_map.get(role.get('label_owner_id'),{}).get('number_label',''))
                wide=re.match(r'^\s*(\d{1,2})[．、]',raw)
                bracket=re.match(r'^\s*【(?:分析与总结|反思与交流)】\s*([（(]\d{1,2}[）)])',raw)
                project=re.match(r'^\s*【(项目[一二三四五六七八九十]+)】',raw)
                unsupported=bool((wide and label.strip().rstrip('.．、')==wide[1])
                    or (bracket and label.translate(str.maketrans('（）','()'))==bracket[1].translate(str.maketrans('（）','()')))
                    or (project and label==project[1]))
                emit('NATIVE_PRINTED_LABEL_SOURCE_PATTERN_UNSUPPORTED' if code=='NATIVE_SEMANTIC_LABEL_SOURCE_MISMATCH' and unsupported
                     else code if CODE.fullmatch(code) else 'NATIVE_SEMANTIC_COMPONENT_INVALID',pid,index,selector=atom)
        except KeyError:emit('NATIVE_SEMANTIC_SERVICE_CONTEXT_OR_SOURCE_GAP',pid,index)
    for entry in bindings:
        pid=entry['paragraph_id']
        if pid not in facts:continue
        if entry.get('action')=='replace' and pid not in mirrors and len(entry['selectors'])!=len(facts[pid]['parts']):
            emit('NATIVE_INLINE_BINDING_REQUIRED',pid,required_part_count=len(facts[pid]['parts']),
                candidate_part_count=len(entry['selectors']),source_input_contract_changed=True)
        if entry.get('action')=='replace' and pid not in mirrors and len(entry['selectors'])==len(facts[pid]['parts']):
            try:validate_source_selector(source_paragraphs[pid],entry['selectors'])
            except ValueError as exc:
                code=str(exc)
                if CODE.fullmatch(code) and code not in {'NATIVE_COMPOSITE_SELECTOR_INVALID','NATIVE_COMPOSITE_SELECTOR_ORDER_INVALID'}:emit(code,pid)
        if entry.get('action')!='exclude' and set(entry['images'])!=set(inventory_by_pid[pid]['image_relationship_ids']):
            emit('NATIVE_IMAGE_BINDING_REQUIRED',pid)
        from services.reference_layout.native_fixed_option_labels import source_fixed_option_candidates, fixed_option_labels
        fixed_candidates=source_fixed_option_candidates(source_paragraphs[pid])
        if fixed_candidates:
            try:fixed=fixed_option_labels(source_paragraphs[pid],entry['selectors'],entry['images'],structure)
            except (ValueError,IndexError) as exc:
                fixed={}
                if CODE.fullmatch(str(exc)):emit(str(exc),pid)
            for hint in fixed_candidates:
                if str(hint['part_index']) not in fixed:
                    emit('NATIVE_SOURCE_FIXED_OPTION_LABEL_BINDING_REQUIRED',pid,hint['part_index'],
                        image_relationship_id=hint['image_relationship_id'],source_option_id=hint['option_id'],
                        required_text_selector=None,required_image_path='option/'+hint['option_id']+'/0',
                        requires_text_component_role=False)
        for index,value in enumerate(entry['selectors']):
            group=None
            try:
                atoms=selector_atoms(value)
                if isinstance(value,list):group=atoms
            except ValueError as exc:
                raw=value if isinstance(value,list) else [value]
                allowed=sorted({item.split('/')[0].replace('`','') for item in raw if isinstance(item,str)
                    and item.split('/')[0].replace('`','') in valid_owners})
                text=facts[pid]['parts'][index] if index<len(facts[pid]['parts']) else ''
                emit(str(exc) if CODE.fullmatch(str(exc)) else 'NATIVE_SELECTOR_INVALID',pid,index,
                    allowed_owners=allowed,source_circled_labels=[c for c in CIRCLES if c in text],
                    contains_backtick=any('`' in item for item in raw if isinstance(item,str)))
                atoms=[item for item in raw if isinstance(item,str)]
            for atom in atoms:inspect(atom,pid,index,group=group)
            text=facts[pid]['parts'][index] if index<len(facts[pid]['parts']) else ''
            numbered=MAIN.match(text)
            if numbered and (pid, index) not in context_parts:
                numbered_owners=[key for key,q in question_map.items() if identity(q.get('number_label'))==('main',numbered[2])]
                # A printed "1" shared by several sections cannot identify all
                # those owners at once. Full semantic compilation still checks
                # the actual section/owner; diagnostics must not invent owners.
                for owner in numbered_owners if len(numbered_owners) == 1 else []:
                    if owner not in {a.partition('/')[0] for a in atoms}:
                        emit('NATIVE_SOURCE_NUMBERED_OWNER_NOT_BOUND',pid,index,allowed_owners=[owner],
                            required_role='question_heading',label_owner_id=owner)
            text=facts[pid]['parts'][index] if index<len(facts[pid]['parts']) else ''
            if not text.strip() and any(not atom.startswith('context/') for atom in atoms):
                emit('NATIVE_EMPTY_SOURCE_PART_HAS_PUBLIC_ATOM',pid,index,required_text_selector=None)
            if re.fullmatch(r'\s*座号\s*[:：]?\s*',text) and any(not a.startswith('context/') for a in atoms):
                emit('NATIVE_SYSTEM_SEAT_LABEL_ASSIGNED_TO_QUESTION',pid,index,source_field='座号',requires_trusted_context_policy=True)
        for rid,selectors in entry['images'].items():
            for atom in flatten_selectors([selectors]): inspect(atom,pid,None,image=rid)
    missing_owners=sorted({owner for owner,target in owners.items() if ':slot:' in target}
        -{atom.partition('/')[0] for atom in seen}
        -covered_range_parents(source, structure, bindings, roles))
    if missing_owners:emit('NATIVE_QUESTION_COVERAGE_INCOMPLETE',allowed_owners=missing_owners)
    for selector in sorted(set(rolemap)-expected):
        location=locations.get(selector,(None,None))
        match=PATH.fullmatch(selector)
        emit('NATIVE_SEMANTIC_ROLE_EXTRA',*location,
            **({'selector':selector} if match and match[1] in valid_owners else {}))
    for (owner,prefix),indexes in paths.items():
        if indexes!=set(range(max(indexes)+1)):
            emit('NATIVE_PUBLIC_ATOM_INDEX_GAP',allowed_owner=owner,path_prefix=prefix,
                present_indices=sorted(indexes),dense_indices=list(range(len(indexes))))
    from .native_prelude_facts import source_prelude_parts
    for proof in source_prelude_parts(source,structure):
        entry=by_pid.get(proof['paragraph_id'],{});values=entry.get('selectors',[])
        index=proof['part_index']
        if entry.get('action')!='replace' or index>=len(values) or values[index]!=proof['selector']:
            emit('NATIVE_PRELUDE_CONTEXT_BINDING_REQUIRED',proof['paragraph_id'],index,
                required_context_selector=proof['selector'],requires_component_role=False)
    groups={g['id']:set(g['question_ids']) for g in structure.get('material_groups',[])}
    descendants={}
    def visit(q):
        leaves=set().union(*(visit(c) for c in q.get('children',[]))) if q.get('children') else {q['id']}
        descendants[q['id']]=leaves;return leaves
    for section in structure['sections']:
        for question in section['questions']:visit(question)
    for group,dependents in groups.items():
        leaves=dependents|set().union(*(descendants.get(owner,{owner}) for owner in dependents))
        group_leaves=set().union(*(descendants.get(owner,{owner}) for owner in dependents))
        parents=[owner for owner in missing_owners if question_map.get(owner,{}).get('children')
            and descendants.get(owner)==group_leaves]
        for entry in bindings:
            pid=entry['paragraph_id']
            if pid not in source_paragraphs or len(parents)!=1:continue
            if not source_paragraphs[pid].findall('./{*}pPr/{*}numPr'):continue
            atoms=[a for value in entry['selectors'] for a in (value if isinstance(value,list) else [value]) if isinstance(a,str)]
            if any(atom.partition('/')[0]==group for atom in atoms):
                emit('NATIVE_PARENT_HEADING_WORD_NUMBERING_PRESENT',pid,allowed_owners=parents,
                    required_role='question_heading',label_owner_id=None,preserve_source_numPr=True,body_only_required=True)
        from services.reference_layout.native_material_order import validate_material_order
        ordered={atom:{'role':rolemap.get(atom,{}).get('role'),
            'label_owner_id':rolemap.get(atom,{}).get('label_owner_id'),
            'source_order':facts[pid]['source_order']} for atom,(pid,_) in locations.items() if pid in facts}
        try: validate_material_order(ordered,{group:dependents},question_map,descendants)
        except ValueError as exc:
            emit(str(exc) if CODE.fullmatch(str(exc)) else 'NATIVE_SEMANTIC_MATERIAL_ORDER_INVALID',allowed_owner=group)
    from .native_binding_diagnostics_assets import choice_and_image_diagnostics
    failures.extend(choice_and_image_diagnostics(source,structure,proposal))
    failures=list({digest(row):row for row in failures}.values())
    # Keep owner/choice failures ahead of repeated ratios when feedback is bounded.
    failures.sort(key=lambda row: 0 if row['code'].startswith('NATIVE_INITIAL_CHOICE') else
        2 if row['code']=='NATIVE_SCIENTIFIC_DISPLAY_RATIO_CHANGED' else 1)
    return {'schema_version':1,'validator':'native-initial-binding-diagnostics.v1',
        'source_sha256':inventory['source_sha256'],'structure_digest':digest(structure),'candidate_digest':digest(candidate),
        'binding_count':len(bindings),'role_count':len(roles),'failure_count':len(failures),
        'failures':failures[:limit],'truncated':len(failures)>limit,'diagnostic_only':True,'adopted':False}
