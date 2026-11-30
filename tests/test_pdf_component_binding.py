"""PDF components must exhaust measured source elements and unchanged question identities."""
import copy
import pytest
from services.workbench.pdf_component_binding import compile_pdf_components
from services.workbench.plan_resume_guard import digest


def fixture():
    structure={'header':{'title':'测试','total_score_x100':100,'duration_minutes':10},'material_groups':[],
        'sections':[{'id':'s','title':'一、填空题','score_x100':100,'questions':[{'id':'q','number_label':'1','kind':'fill_blank','score_x100':100}]}]}
    bbox={'x':10,'y':20,'width':100,'height':15}
    record={'source_sha256':'a'*64,'version':1,'layout':{'pages':[{'page':1,'page_size_pt':{'width':595,'height':842},
        'physical_page_status':'pdf_mediabox','elements':[{'id':'line-1','type':'text','text':'1. 这是原始题目。','bbox':bbox}]}]}}
    payload={'source_sha256':'a'*64,'layout_version':1,'structure_digest':digest(structure),'furniture':[],'exclusions':[],
        'components':[{'id':'c1','page':1,'source_ids':['line-1'],'owner':'q','component_path':'prompt/0','type':'text',
        'bbox':bbox,'style':{'font_family':'宋体','font_size_pt':12,'line_height_pt':15},'semantic_role':'question_stem','label_owner_id':'q'}]}
    return record,structure,payload


def test_measured_component_is_derived_not_ordinary_reflow():
    record,structure,payload=fixture();result=compile_pdf_components(record,structure,payload)
    assert result['publication_approved'] is False
    assert result['components'][0]['template_target']=='s:slot:1'
    assert result['components'][0]['bbox']==record['layout']['pages'][0]['elements'][0]['bbox']


def test_missing_unknown_or_duplicate_source_cannot_pass():
    record,structure,payload=fixture()
    for mutation in ['missing','duplicate','unknown']:
        p=copy.deepcopy(payload)
        if mutation=='missing':p['components']=[]
        elif mutation=='duplicate':p['components']*=2
        else:p['components'][0]['source_ids']=['not-present']
        with pytest.raises(ValueError):compile_pdf_components(record,structure,p)


def test_old_question_cannot_be_excluded_as_watermark():
    record,structure,payload=fixture();payload['components']=[];payload['exclusions']=[{'source_id':'line-1','reason':'scanner_watermark'}]
    with pytest.raises(ValueError,match='CANNOT_BE_OMITTED'):compile_pdf_components(record,structure,payload)


def test_source_digest_and_original_geometry_are_mandatory():
    record,structure,payload=fixture();bad=copy.deepcopy(payload);bad['source_sha256']='b'*64
    with pytest.raises(ValueError,match='SOURCE_CHANGED'):compile_pdf_components(record,structure,bad)
    payload['components'][0]['bbox']={'x':0,'y':0,'width':595,'height':842}
    with pytest.raises(ValueError,match='GEOMETRY_EXPANDED'):compile_pdf_components(record,structure,payload)


def test_question_text_cannot_be_relabelled_as_an_asset_to_omit_it():
    record,structure,payload=fixture();row=payload['components'][0]
    row.update(type='asset',semantic_role='diagram',diagram_kind='scientific',
        diagram_shape={'family':'illustration','panel_count':1,'aspect_ratio':1})
    with pytest.raises(ValueError,match='ASSET_SOURCE_UNPROVEN'):compile_pdf_components(record,structure,payload)


def test_parent_alias_cannot_duplicate_first_child_public_atom():
    record,structure,payload=fixture();parent=structure['sections'][0]['questions'][0]
    parent.update(kind='material_group',material_group_id='group',children=[{'id':'child','number_label':'（1）','kind':'fill_blank','score_x100':50},{'id':'child2','number_label':'（2）','kind':'fill_blank','score_x100':50}])
    structure['material_groups']=[{'id':'group','question_ids':['q'],'source_pages':[1]}]
    second=copy.deepcopy(record['layout']['pages'][0]['elements'][0]);second['id']='line-2';second['bbox']['y']=50
    record['layout']['pages'][0]['elements'].append(second)
    row=copy.deepcopy(payload['components'][0]);row.update(id='c2',owner='child',source_ids=['line-2'],bbox=second['bbox'])
    payload['components'].append(row);payload['structure_digest']=digest(structure)
    with pytest.raises(ValueError,match='PROJECTED_ATOM_DUPLICATE'):compile_pdf_components(record,structure,payload)
