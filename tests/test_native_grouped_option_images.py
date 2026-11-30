from io import BytesIO
from unittest.mock import patch
from docx import Document
from docx.shared import Inches
from PIL import Image
import pytest
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_image_groups import group_parts
from services.workbench.native_initial_choices import validate_initial_choices
from services.reference_layout.native_material_order import validate_material_order


def picture_source():
    data=BytesIO();Image.new('RGB',(400,80),'white').save(data,format='PNG')
    doc=Document();doc.add_paragraph().add_run().add_picture(BytesIO(data.getvalue()),width=Inches(4),height=Inches(.8))
    out=BytesIO();doc.save(out);raw=out.getvalue();_,ps=source_tree(raw);p=ps['xml-p1']
    rid=p.xpath('.//*[local-name()="blip"]')[0].get('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed')
    return raw,p,rid


def test_group_has_four_explicit_source_matched_options_in_unchanged_frame():
    raw,p,rid=picture_source();selectors=[f'q1/option/{c}/0' for c in 'ABCD']
    proof={'labels':list('ABCD'),'cuts_px':[0,100,200,300,400],'image_size_px':[400,80],'caption_top_ratio':.8}
    with patch('services.reference_layout.native_image_groups.atlas_proof',return_value=proof):
        tiles=group_parts(raw,p,rid,selectors)
        assert [t['frame_points'] for t in tiles]==[[72,57.6]]*4
        with pytest.raises(ValueError):group_parts(raw,p,rid,list(reversed(selectors)))
    structure={'sections':[{'questions':[{'id':'q1','kind':'single_choice','children':[]}]}]}
    validate_initial_choices(structure,[{'selectors':[],'images':{rid:selectors}}])
    with pytest.raises(ValueError):validate_initial_choices(structure,[{'selectors':[],'images':{rid:'q1/prompt/0'}}])


def test_shared_diagram_can_follow_children_but_cannot_cross_next_main_question():
    questions={'p':{'children':[{}],'number_label':'20'},'next':{'number_label':'21'},'c':{'number_label':'(1)'}}
    descendants={'p':{'c'},'c':{'c'},'next':{'next'}}
    values={'g/prompt/0':{'source_order':10,'role':'passage','label_owner_id':'p','numbering_role':{'verified':True}},
            'c/prompt/0':{'source_order':11,'role':'question_stem','label_owner_id':'c'},
            'g/prompt/1':{'source_order':12,'role':'diagram','label_owner_id':None},
            'next/prompt/0':{'source_order':13,'role':'question_heading','label_owner_id':'next','numbering_role':{'verified':True}}}
    validate_material_order(values,{'g':{'p'}},questions,descendants)
    values['g/prompt/1']['source_order']=14
    with pytest.raises(ValueError):validate_material_order(values,{'g':{'p'}},questions,descendants)
    values['g/prompt/1']['source_order']=12;values['g/prompt/1']['role']='passage'
    with pytest.raises(ValueError):validate_material_order(values,{'g':{'p'}},questions,descendants)
