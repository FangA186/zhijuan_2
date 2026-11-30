from copy import deepcopy
from io import BytesIO
from docx import Document
import pytest
from services.workbench.native_gap_binding import normalize_embedded_gaps


def fixture(duplicate=False):
    d=Document();d.add_paragraph('First part    32    final part.')
    if duplicate:d.add_paragraph('Another    32    duplicate.')
    stream=BytesIO();d.save(stream)
    structure={'sections':[{'questions':[{'id':'q32','number_label':'32','kind':'fill_blank'}]}],
               'material_groups':[{'id':'material','question_ids':['q32']}]}
    candidate={'bindings':[{'paragraph_id':f'xml-p{i+1}','selectors':[f'material/prompt/{i}'],'images':[],'action':'replace'} for i in range(2 if duplicate else 1)],
               'component_roles':[{'selector':f'material/prompt/{i}','role':'passage','label_owner_id':None} for i in range(2 if duplicate else 1)],'asset_semantics':[]}
    return stream.getvalue(),structure,candidate


def test_only_source_proven_gap_is_split_without_mutating_candidate():
    source,structure,candidate=fixture();old=deepcopy(candidate)
    result=normalize_embedded_gaps(source,structure,candidate)
    assert candidate==old
    assert result['bindings'][0]['selectors']==[['material/prompt/0','q32/prompt/0','material/prompt/1']]
    assert {r['selector']:r['role'] for r in result['component_roles']}['q32/prompt/0']=='response_blank'
    assert normalize_embedded_gaps(source,structure,result)==result


def test_duplicate_printed_gap_is_ambiguous_not_guessed():
    with pytest.raises(ValueError,match='SOURCE_AMBIGUOUS'):normalize_embedded_gaps(*fixture(True))


def test_partial_incidental_numbers_do_not_create_missing_question_bindings():
    source,structure,candidate=fixture()
    structure['sections'][0]['questions'].append({'id':'q33','number_label':'33','kind':'fill_blank'})
    structure['material_groups'][0]['question_ids'].append('q33')
    assert normalize_embedded_gaps(source,structure,candidate)==candidate
