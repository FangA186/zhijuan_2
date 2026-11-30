"""Repeated printed numbers cannot identify owners across unrelated sections."""
from tests.test_native_binding_diagnostics import NativeBindingDiagnosticsTests
from tests.test_native_public_renderer import source
from services.workbench.native_binding_diagnostics import binding_diagnostics


def test_repeated_labels_do_not_invent_multiple_required_owners():
    _,structure,payload=NativeBindingDiagnosticsTests().candidate()
    for question in structure['sections'][0]['questions']:question['number_label']='1'
    payload['bindings'][0]['selectors']=['q1/prompt/0']
    payload['component_roles']=[{'selector':'q1/prompt/0','role':'question_heading','label_owner_id':'q1'}]
    result=binding_diagnostics(source('1. Example question'),structure,payload)
    assert not any(row['code']=='NATIVE_SOURCE_NUMBERED_OWNER_NOT_BOUND' for row in result['failures'])
    assert any(row['code']=='NATIVE_QUESTION_COVERAGE_INCOMPLETE' for row in result['failures'])
