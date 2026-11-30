"""Repeated options can print once only when every public value equals the shared bank."""
import copy
import pytest
from services.reference_layout.native_shared_choice_projection import consumed_shared_options,shape_projection,compose_shared_choice_atoms
from services.reference_layout.native_public import public_atoms
from services.exam.student_generation_input import component_shape_matches

BANK={'component_paths':['prompt/0','prompt/1'],'option_ids':['A','B'],'source_labels':['①','②']}


def fixture():
    public={'local_id':'g','kind':'material_group','prompt':[{'type':'text','text':v} for v in ['木','火']],
        'options':[],'children':[],'score_x100':0,'material_ids':['m'],'material_group_id':'m','answer_space_lines':0}
    for n in range(2):
        public['children'].append({'local_id':f'q{n}','kind':'multiple_choice','prompt':[{'type':'text','text':'____'}],
            'options':[{'id':x,'content':[{'type':'text','text':v}]} for x,v in [('A','木'),('B','火')]],
            'children':[],'score_x100':100,'material_ids':['m'],'answer_space_lines':0})
    return public


def test_exact_duplicates_are_consumed_once_without_changing_candidate():
    public=fixture();original=copy.deepcopy(public);atoms=public_atoms([public])
    rendered,records=compose_shared_choice_atoms([public],atoms,{'g':BANK})
    assert len(consumed_shared_options(public,BANK))==4
    assert not any('/option/' in k for k in rendered)
    assert rendered['g/prompt/0']==('text','木') and rendered['g/prompt/1']==('text','火')
    assert records[0]['all_public_option_values_preserved'] is True
    assert public==original and len(atoms)==8


def test_changed_missing_extra_or_reordered_options_are_rejected():
    for mutation in ['changed','missing','extra','reordered']:
        public=fixture();options=public['children'][0]['options']
        if mutation=='changed':options[0]['content'][0]['text']='水'
        if mutation=='missing':options.pop()
        if mutation=='extra':options.append({'id':'C','content':[{'type':'text','text':'水'}]})
        if mutation=='reordered':options.reverse()
        with pytest.raises(ValueError):shape_projection(public,{'shared_choice_bank':BANK})


def test_ambiguous_bank_or_undeclared_bank_does_not_hide_options():
    public=fixture();public['prompt'][1]['text']='木'
    with pytest.raises(ValueError,match='AMBIGUOUS'):consumed_shared_options(public,BANK)
    original=fixture();assert shape_projection(original,{}) is original
    assert any('/option/' in k for k in public_atoms([original]))


def test_numbered_bank_cannot_change_printed_labels():
    public=fixture();public['prompt'][0]['text']='①木'
    assert consumed_shared_options(public,BANK)
    public['prompt'][0]['text']='②木'
    with pytest.raises(ValueError,match='NUMBERING_CONFLICT'):consumed_shared_options(public,BANK)


def test_letter_bank_preserves_exact_labels_and_option_values():
    bank={**BANK,'source_labels':['A','B']}
    public=fixture();public['prompt'][0]['text']='A. 木';public['prompt'][1]['text']='B. 火'
    assert len(consumed_shared_options(public,bank))==4
    public['prompt'][0]['text']='B. 木'
    with pytest.raises(ValueError,match='LABEL_MISMATCH'):consumed_shared_options(public,bank)
