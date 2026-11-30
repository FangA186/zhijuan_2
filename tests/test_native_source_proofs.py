from io import BytesIO
from docx import Document
import pytest
from services.reference_layout.native_manifest import source_tree
from services.reference_layout.native_option_tables import option_table_labels, validate_table_role
from services.reference_layout.native_semantic_roles import TABLE_ROLES
from services.workbench.native_exam_prelude import identify
from services.workbench.native_virtual_groups import covered_range_parents
from services.workbench.native_source_scaffolding import normalize_scaffolding


def source(doc):
    buf=BytesIO();doc.save(buf);return buf.getvalue()


def test_choice_layout_table_requires_actual_consecutive_labels_and_matching_owner_path():
    doc=Document();table=doc.add_table(rows=2,cols=2)
    for cell,label in zip([c for row in table.rows for c in row.cells], 'ABCD'):
        cell.text=label+'．选项文字'
    root,_=source_tree(source(doc));native=next(root.iter('{*}tbl'))
    assert list(option_table_labels(native).values())==list('ABCD')
    fact={'table_coordinates':{},'source_option_label':'A'}
    validate_table_role(fact,'option','q1/option/A/0',TABLE_ROLES)
    with pytest.raises(ValueError):validate_table_role(fact,'option','q1/option/B/0',TABLE_ROLES)
    with pytest.raises(ValueError):validate_table_role({'table_coordinates':{}},'question_stem','q1/prompt/0',TABLE_ROLES)
    table.cell(0,0).text='年份'
    root,_=source_tree(source(doc))
    assert option_table_labels(next(root.iter('{*}tbl')))=={}


def test_only_finite_notices_are_system_context():
    structure={'header':{},'sections':[]}
    assert identify('1．本卷为试题卷。考生必须在答题卡上解题作答，写在试题卷、草稿纸上的答案无效。',structure)[0]=='context/notice/answer_sheet'
    assert identify('1．请根据材料回答：为什么要爱护地球？',structure) is None


def test_virtual_range_requires_source_range_and_exact_children():
    doc=Document();doc.add_paragraph('读图，完成1～3题。');raw=source(doc)
    children=[{'id':f'q{i}','number_label':str(i),'children':[]} for i in range(1,4)]
    structure={'sections':[{'questions':[{'id':'set1','number_label':'1–3','children':children,'material_group_id':'mg'}]}],
               'material_groups':[{'id':'mg','question_ids':['set1']}]}
    binding=[{'paragraph_id':'xml-p1','action':'replace','selectors':['mg/prompt/0']}]
    roles=[{'selector':'mg/prompt/0','role':'reading_instruction'}]
    assert covered_range_parents(raw,structure,binding,roles)=={'set1'}
    children[-1]['number_label']='4'
    assert not covered_range_parents(raw,structure,binding,roles)


def test_scaffolding_never_invents_nonempty_question_mapping():
    doc=Document();doc.add_paragraph('注意事项：');doc.add_paragraph('1．一道未绑定的真实题目');doc.add_paragraph()
    payload={'bindings':[{'paragraph_id':'xml-p1','action':'replace','selectors':['q1/prompt/0'],'images':[]}],
             'component_roles':[{'selector':'q1/prompt/0','role':'question_stem'}],'asset_semantics':[]}
    normalized=normalize_scaffolding(source(doc),{'header':{},'sections':[]},payload)
    assert payload['bindings'][0]['selectors']==['q1/prompt/0']
    assert normalized['bindings'][0]['selectors']==['context/notice/heading']
    assert {r['paragraph_id'] for r in normalized['bindings']}=={'xml-p1','xml-p3'}
    assert normalized['component_roles']==[]
