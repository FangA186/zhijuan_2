"""Strict source-covered component bindings for PDF-origin editable paper layouts."""
from copy import deepcopy
import math,re
from .plan_resume_guard import digest
from services.reference_layout.native_semantics import question_slots_v2

ROLES={'question_stem','question_heading','passage','material_title','reading_instruction','option','response_blank','diagram'}
PATH=re.compile(r'(prompt/\d{1,2}|option/[A-D]/\d{1,2})\Z')
FONTS={'宋体','黑体','楷体','Times New Roman','Arial'}


def _box(value,page):
    if not isinstance(value,dict) or set(value)!={'x','y','width','height'}:raise ValueError('PDF_COMPONENT_BOX_INVALID')
    if any(type(v) not in (int,float) or not math.isfinite(v) for v in value.values()):raise ValueError('PDF_COMPONENT_BOX_INVALID')
    x,y,w,h=(value[k] for k in ('x','y','width','height'));size=page['page_size_pt']
    if min(x,y)<0 or min(w,h)<=0 or x+w>size['width']+.1 or y+h>size['height']+.1:raise ValueError('PDF_COMPONENT_BOX_OUTSIDE_PAGE')
    return value


def _style(style):
    if not isinstance(style,dict) or set(style)-{'font_family','font_size_pt','line_height_pt','bold','alignment','auto_script_spacing'}:raise ValueError('PDF_COMPONENT_STYLE_INVALID')
    size=style.get('font_size_pt');line=style.get('line_height_pt')
    if type(size) not in (int,float) or not 6<=size<=36 or type(line) not in (int,float) or not size<=line<=size*2:raise ValueError('PDF_COMPONENT_FONT_INVALID')
    if 'auto_script_spacing' in style and type(style['auto_script_spacing']) is not bool:raise ValueError('PDF_COMPONENT_STYLE_INVALID')
    if style.get('font_family') not in FONTS or type(style.get('bold',False)) is not bool or style.get('alignment','left') not in {'left','center','right'}:raise ValueError('PDF_COMPONENT_STYLE_INVALID')


def compile_pdf_components(record,structure,payload):
    if set(payload)!={'source_sha256','layout_version','structure_digest','components','furniture','exclusions'}:raise ValueError('PDF_COMPONENT_REQUEST_INVALID')
    if (payload['source_sha256']!=record.get('source_sha256') or payload['layout_version']!=record.get('version')
            or payload['structure_digest']!=digest(structure)):raise ValueError('PDF_COMPONENT_SOURCE_CHANGED')
    pages={p['page']:p for p in record['layout']['pages']};elements={}
    for page in pages.values():
        if page.get('physical_page_status') not in {'pdf_mediabox','source_document','document_render'}:raise ValueError('PDF_COMPONENT_PAGE_UNMEASURED')
        for e in page['elements']:
            if e['id'] in elements:raise ValueError('PDF_COMPONENT_SOURCE_DUPLICATE')
            elements[e['id']]=(page,e)
    owners=question_slots_v2(structure);used=set();atoms=set();components=[];ids=set();projected=set()
    for component in payload['components']:
        allowed={'id','page','source_ids','owner','component_path','type','bbox','style','semantic_role','label_owner_id','diagram_kind','diagram_shape'}
        if not isinstance(component,dict) or set(component)-allowed:raise ValueError('PDF_COMPONENT_FIELDS_INVALID')
        row=deepcopy(component);owner=row.get('owner');path=row.get('component_path')
        if owner not in owners or not isinstance(path,str) or not PATH.fullmatch(path):raise ValueError('PDF_COMPONENT_OWNER_INVALID')
        if row.get('id') in ids or (owner,path) in atoms:raise ValueError('PDF_COMPONENT_ATOM_DUPLICATE')
        if (owners[owner],path) in projected:raise ValueError('PDF_COMPONENT_PROJECTED_ATOM_DUPLICATE')
        projected.add((owners[owner],path))
        ids.add(row['id']);atoms.add((owner,path));page=pages.get(row.get('page'))
        if page is None:raise ValueError('PDF_COMPONENT_PAGE_INVALID')
        box=_box(row.get('bbox'),page);source_ids=row.get('source_ids')
        if not isinstance(source_ids,list) or not source_ids or len(set(source_ids))!=len(source_ids):raise ValueError('PDF_COMPONENT_SOURCE_IDS_REQUIRED')
        sources=[]
        for source_id in source_ids:
            if source_id not in elements or source_id in used or elements[source_id][0]['page']!=page['page']:raise ValueError('PDF_COMPONENT_SOURCE_COVERAGE_INVALID')
            used.add(source_id);sources.append(elements[source_id][1])
        for source in sources:
            b=source.get('bbox') or {}
            if not b or b['x']<box['x']-3 or b['y']<box['y']-5 or b['x']+b['width']>box['x']+box['width']+3 or b['y']+b['height']>box['y']+box['height']+5:
                raise ValueError('PDF_COMPONENT_SOURCE_BOX_MISMATCH')
        kind=row.get('type');role=row.get('semantic_role')
        if role not in ROLES or kind not in {'text','asset'} or (kind=='asset')!=(role=='diagram'):raise ValueError('PDF_COMPONENT_ROLE_INVALID')
        if kind=='text':
            union={'x':min(e['bbox']['x'] for e in sources),'y':min(e['bbox']['y'] for e in sources)}
            union.update(width=max(e['bbox']['x']+e['bbox']['width'] for e in sources)-union['x'],
                         height=max(e['bbox']['y']+e['bbox']['height'] for e in sources)-union['y'])
            if abs(box['x']-union['x'])>3 or abs(box['y']-union['y'])>5 or box['width']>union['width']+6 or box['height']>union['height']+10:
                raise ValueError('PDF_COMPONENT_SOURCE_GEOMETRY_EXPANDED')
            _style(row.get('style'));text='\n'.join(e.get('text','') for e in sources)
            if not text.strip():raise ValueError('PDF_COMPONENT_SOURCE_TEXT_EMPTY')
            row['source_text']=text
            from .pdf_component_numbering import numbering_facts
            numbering=numbering_facts(row,structure);body=numbering.pop('source_body')
            row.update(numbering)
            from .pdf_component_scores import source_scores
            row.update(source_scores(text,row.get('label_owner_id') or owner,structure))
            score=row.get('printed_scores') or {}
            if score.get('mode')=='leading_part':body=body.strip()[len(score['prefix']):]
            row['max_characters']=max(1,len(body.strip()))
        else:
            if any(s.get('type') not in {'image','diagram','figure'} for s in sources):
                raise ValueError('PDF_COMPONENT_ASSET_SOURCE_UNPROVEN')
            from .native_asset_semantics import validate_asset_semantics
            semantics={k:row.get(k) for k in ('diagram_kind','diagram_shape')}
            geometry=sources[0].get('source_graphic_geometry') if len(sources)==1 else None
            if geometry:
                wanted={'node_count':geometry['node_count'],'blank_node_count':len(geometry['blank_indices']),'edges':geometry['edges']}
                if semantics!={'diagram_kind':'mind_map','diagram_shape':wanted} or sources[0].get('source_owner')!=owner:raise ValueError('PDF_SOURCE_GRAPHIC_TOPOLOGY_CHANGED')
                row['source_graphic_geometry']=deepcopy(geometry)
            validate_asset_semantics({'q/prompt/0':semantics},[{'images':{'rId':'q/prompt/0'}}],{'q':'slot'})
        row['template_target']=owners[owner];components.append(row)
    from .pdf_component_furniture import compile_furniture
    furniture,excluded=compile_furniture(payload['furniture'],payload['exclusions'],pages,elements,used,structure)
    if used!=set(elements):raise ValueError('PDF_COMPONENT_UNCLASSIFIED_SOURCE')
    from .pdf_component_scores import validate_score_closure
    validate_score_closure(components,furniture,structure)
    required=set(owners.values())
    if required!={c['template_target'] for c in components}:raise ValueError('PDF_COMPONENT_QUESTION_COVERAGE_INCOMPLETE')
    grouped={}
    for owner,path in atoms:
        prefix,index=path.rsplit('/',1);grouped.setdefault((owner,prefix),set()).add(int(index))
    if any(sorted(indexes)!=list(range(len(indexes))) for indexes in grouped.values()):raise ValueError('PDF_COMPONENT_INDEX_GAP')
    result={'version':1,'mode':'pdf_components','source_sha256':record['source_sha256'],
        'layout_version':record['version'],'structure_digest':digest(structure),'question_slots':owners,
        'source_layout_digest':digest(record['layout']),'source_geometry_corrections_digest':record.get('source_geometry_corrections_digest'),
        'source_image_inventory_digest':record.get('source_image_inventory_digest'),'source_region_inventory_digest':record.get('source_region_inventory_digest'),
        'pages':[{'page':p['page'],'page_size_pt':p['page_size_pt']} for p in pages.values()],
        'components':components,'furniture':furniture,'exclusions':excluded,'publication_approved':False}
    from .pdf_component_font_metrics import bind_metrics
    bind_metrics(result,record)
    result['source_font_calibration_digest']=digest(record.get('source_font_calibration',[]))
    return {**result,'digest':digest(result)}
