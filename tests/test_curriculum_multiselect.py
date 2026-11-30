from types import SimpleNamespace
import pytest
from services.curriculum.selection import resolve_selection
from services.requirements.catalogue import expand


def repo(subjects=None):
    subjects = subjects or {'a':'英语','b':'英语'}
    materials = {key:SimpleNamespace(id=key,title='同名教材',is_visible=True,subject_name=value,dims={}) for key,value in subjects.items()}
    tree=[{'id':'unit','title':'同名单元','child_nodes':[
        {'id':'chapter1','title':'章节一'}, {'id':'chapter2','title':'章节二'}]}]
    return SimpleNamespace(get_material_by_id=materials.get,get_chapter_tree=lambda mid:tree)


def test_partial_parent_keeps_only_checked_children():
    value=resolve_selection([{'material_id':'a','node_ids':['chapter1']}],repository=repo())
    unit=value['textbooks'][0]['selected_units'][0]
    assert unit['selection']=='partial'
    assert [x['node_id'] for x in unit['children']]==['chapter1']
    assert set(value['allowed_leaf_ids'])==expand(value['catalogue'],[unit['scoped_id']])
    assert not any(n['source_node_id']=='chapter2' for n in value['catalogue'].values())


def test_all_unit_expands_without_double_counting_child():
    value=resolve_selection([{'material_id':'a','node_ids':['unit','chapter1']}],repository=repo())
    assert value['textbooks'][0]['node_ids']==['chapter1','chapter2']
    assert len(value['allowed_leaf_ids'])==2


def test_same_ids_and_titles_across_books_stay_separate():
    value=resolve_selection([{'material_id':'a','node_ids':['chapter1']},{'material_id':'b','node_ids':['chapter2']}],repository=repo())
    assert len(value['textbooks'])==2
    assert len(value['allowed_leaf_ids'])==2
    assert {x['material_id'] for x in value['catalogue'].values()}=={'a','b'}


@pytest.mark.parametrize('selection',[
    [], [{'material_id':'a','node_ids':[]}], [{'material_id':'a','node_ids':['missing']}],
    [{'material_id':'a','node_ids':['chapter1'],'catalogue_hash':'stale'}],
    [{'material_id':'a','node_ids':['unit']},{'material_id':'a','node_ids':['unit']}],
])
def test_invalid_or_stale_scope_rejected(selection):
    with pytest.raises(ValueError):resolve_selection(selection,repository=repo())


def test_cross_subject_is_not_silently_treated_as_one_subject():
    with pytest.raises(ValueError,match='同学科'):
        resolve_selection([{'material_id':'a','node_ids':['unit']},{'material_id':'b','node_ids':['unit']}],repository=repo({'a':'英语','b':'历史'}))
