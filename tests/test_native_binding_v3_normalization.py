"""Source-only normalization retains atoms and rejects unrelated content."""
from io import BytesIO
from docx import Document
from services.workbench.native_inline_choice_binding import normalize_inline_choices
from services.reference_layout.native_numbering_roles import compile_numbering_role,render_numbering_role
from services.reference_layout.native_material_order import validate_material_order
import pytest


def test_flat_inline_choice_proposal_gets_only_missing_outer_part_container():
    d=Document();d.add_paragraph('1．土（ ）    ①tǔ    ②dǔ');b=BytesIO();d.save(b)
    selectors=['q/prompt/0','q/option/A/0','q/option/B/0']
    c={'bindings':[{'paragraph_id':'xml-p1','action':'replace','selectors':selectors,'images':[]}],
       'component_roles':[{'selector':s,'role':'question_stem' if i==0 else 'option','label_owner_id':'q' if i==0 else None} for i,s in enumerate(selectors)]}
    st={'sections':[{'questions':[{'id':'q','kind':'multiple_choice'}]}]}
    result=normalize_inline_choices(b.getvalue(),st,c)
    assert result['bindings'][0]['selectors']==[selectors]
    assert c['bindings'][0]['selectors']==selectors
    assert result['component_roles']==c['component_roles']


def test_chinese_section_ordinal_only_for_actual_composite():
    owner={'p':{'number_label':'2','children':[{'id':'q'}]}}
    role=compile_numbering_role('二、看图识字。','p',owner)
    assert render_numbering_role('二、看图识字。','看图选词。',role)=='二、看图选词。'
    with pytest.raises(ValueError,match='NUMBERING_CONFLICT'):render_numbering_role('二、看图识字。','三、错误题号',role)
    assert compile_numbering_role('二、看图识字。','p',{'p':{'number_label':'2'}}) is None


def test_material_must_precede_leaf_image_and_blank_components():
    compiled={'g/prompt/0':{'role':'passage','source_order':1},'q/prompt/0':{'role':'diagram','source_order':2}}
    args=({'g':{'q'}},{'q':{}},{'q':{'q'}})
    validate_material_order(compiled,*args,include_leaf_components=True)
    compiled['g/prompt/0']['source_order']=3
    with pytest.raises(ValueError,match='MATERIAL_ORDER_INVALID'):validate_material_order(compiled,*args,include_leaf_components=True)


def test_inline_response_components_are_not_extra_blank_paragraphs():
    from services.workbench.native_requirements import answer_space_requirements
    entry={'action':'replace','answer_space_for':'q','selectors':['q/prompt/0'],'images':{}}
    profile={'components':{'q/prompt/0':{'role':'response_blank'}}}
    assert answer_space_requirements({'entries':[entry]},{'q':'slot'},profile)=={'slot':0}
    profile['components']['q/prompt/0']['role']='question_stem'
    with pytest.raises(ValueError,match='INLINE_ANSWER_SPACE_BINDING_INVALID'):
        answer_space_requirements({'entries':[entry]},{'q':'slot'},profile)
    entry['answer_space_for']='other'
    with pytest.raises(ValueError):answer_space_requirements({'entries':[entry]},{'q':'slot'},profile)


def test_finite_public_figure_caption_is_not_question_prose():
    from services.reference_layout.native_public_metadata import public_figure_caption,restore_blank_metadata
    st={'sections':[{'questions':[{'id':'q','number_label':'18'}]}]}
    assert public_figure_caption('（第18题图）',st)=='（第18题图）'
    assert public_figure_caption('（第19题图）',st) is None
    assert public_figure_caption('（第18题图：答案A）',st) is None
    assert restore_blank_metadata('（以下留作解答区域）',st,{})=='（以下留作解答区域）'
