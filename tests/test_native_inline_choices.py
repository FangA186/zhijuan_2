"""Circled choices retain source labels, spacing and independent public options."""
import copy
from io import BytesIO
import pytest
from docx import Document
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_semantics import compile_profile
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_selectors import selector_atoms
from tests.test_native_public_renderer import source,question

TEXT='1．木 （        ）        ①mù                 ②nù'
SELECTORS=['q1/prompt/0','q1/option/A/0','q1/option/B/0']


def fixture():
    structure={'header':{'title':'测试','total_score_x100':200,'duration_minutes':10},'material_groups':[],'unresolved':[],'sections':[{'id':'s','title':'选择题','questions':[{'id':'q1','number_label':'1','kind':'multiple_choice','score_x100':200}]}]}
    bindings=[{'paragraph_id':'xml-p1','action':'replace','selectors':[SELECTORS],'images':{}}]
    roles=[{'selector':s,'role':'question_stem' if i==0 else 'option','label_owner_id':'q1' if i==0 else None}
           for i,s in enumerate(SELECTORS)]
    raw=source(TEXT);manifest=compile_native_manifest(raw,structure,bindings)
    return raw,structure,manifest,roles


def test_actual_docx_has_fresh_public_stem_and_original_circled_labels():
    raw,st,m,roles=fixture();profile=compile_profile(raw,st,m,roles)
    q=question();q.update(local_id='q1',kind='multiple_choice',score_x100=200,
        prompt=[{'type':'text','text':'土（ ）'}],options=[{'id':x,'content':[{'type':'text','text':t}]} for x,t in [('A','tǔ'),('B','dǔ')]])
    data=render_native_public(raw,st,m,[q],numbering_roles=profile['numbering_roles'])
    text=Document(BytesIO(data)).paragraphs[0].text
    assert text=='1．土（ ）        ①tǔ                 ②dǔ'
    assert '木' not in text and 'mù' not in text
    assert profile['components'][SELECTORS[1]]['max_characters']==4


@pytest.mark.parametrize('text',['1．木 ①mù ①nù','1．木 ②mù ③nù','木  ①mù  ②nù','1．木  ①  ②nù','1．木①mù②nù'])
def test_missing_duplicate_or_unspaced_source_rejected(text):
    with pytest.raises(ValueError):
        compile_native_manifest(source(text),{},[{'paragraph_id':'xml-p1','action':'replace','selectors':[SELECTORS]}])


def test_cross_owner_and_nonconsecutive_option_paths_rejected():
    for selectors in [['q1/prompt/0','q2/option/A/0','q1/option/B/0'],['q1/prompt/0','q1/option/B/0','q1/option/C/0']]:
        with pytest.raises(ValueError):selector_atoms(selectors)


def test_semantic_role_cannot_hide_options_as_stems():
    raw,st,m,roles=fixture();roles[1]['role']='question_stem'
    with pytest.raises(ValueError,match='INLINE_CHOICE_ROLE_INVALID'):compile_profile(raw,st,m,roles)


def test_wrong_generated_question_number_rejected():
    raw,st,m,roles=fixture();profile=compile_profile(raw,st,m,roles)
    q=question();q.update(local_id='q1',kind='multiple_choice',score_x100=200,
        prompt=[{'type':'text','text':'2．土（ ）'}],options=[{'id':x,'content':[{'type':'text','text':'tǔ'}]} for x in 'AB'])
    with pytest.raises(ValueError,match='NUMBERING_CONFLICT'):
        render_native_public(raw,st,m,[q],numbering_roles=profile['numbering_roles'])
