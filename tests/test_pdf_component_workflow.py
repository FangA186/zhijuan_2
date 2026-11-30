"""PDF admission must remain bound to source, structure and immutable furniture."""
from copy import deepcopy
import hashlib
import pytest
from services.workbench.pdf_component_workflow import freeze_pdf_components
from services.workbench.pdf_component_binding import compile_pdf_components
from services.workbench.plan_resume_guard import digest
from tests.test_pdf_component_binding import fixture


class Store:
    def read(self,key):return b'background'


def setup(monkeypatch):
    record,structure,payload=fixture();structure.update(template_id='template',version=2)
    payload['structure_digest']=digest(structure);bundle={'complete':True}
    binding=compile_pdf_components(record,structure,payload)
    saved={'status':'DRAFT_ONLY_READY','publication_approved':False,'binding':binding,
        'backgrounds':[{'page':1,'storage_key':'bg','sha256':hashlib.sha256(b'background').hexdigest()}],
        'source_basis':{'reference_record_digest':digest(record),'bundle_digest':digest(bundle),
            'primary_pdf_sha256':hashlib.sha256(b'pdf').hexdigest()}}
    state={'structure':structure,'reference_layout':record,'pdf_component_template':saved}
    monkeypatch.setattr('services.workbench.pdf_component_source.read_pdf_source',lambda *a:(record,b'pdf'))
    return state,bundle


def test_frozen_pdf_records_are_draft_only_and_content_addressed(monkeypatch):
    state,bundle=setup(monkeypatch);frozen=freeze_pdf_components(state,bundle,Store())
    assert frozen['mode']=='pdf_components' and frozen['structure_version']==2
    assert 'source_text' not in str(frozen)


@pytest.mark.parametrize('change',['structure','source','bundle','binding','background'])
def test_each_source_or_content_change_rejects_frozen_pdf(monkeypatch,change):
    state,bundle=setup(monkeypatch)
    if change=='structure':state['structure']['version']+=1
    if change=='source':state['reference_layout']['version']+=1
    if change=='bundle':bundle['complete']=False
    if change=='binding':state['pdf_component_template']['binding']['components'][0]['max_characters']+=1
    if change=='background':state['pdf_component_template']['backgrounds'][0]['sha256']='0'*64
    with pytest.raises(ValueError):freeze_pdf_components(state,bundle,Store())


def test_render_accepts_local_stage_transition_but_rejects_version_change(monkeypatch):
    from services.workbench.pdf_component_workflow import pdf_render_context
    current={'version':3,'exam_id':'exam','state':{'structure':{},'reference_layout':{},
        'pdf_component_template':{'binding':{}},'workflow':{'stage':'generating'}}}
    monkeypatch.setattr('services.workbench.pdf_component_workflow.job_pdf_context',lambda job:(current,current['state']['pdf_component_template']))
    local=deepcopy(current);local['state']['workflow']['stage']='rendering'
    assert pdf_render_context(local,{})[0]['backend']=='pdf_components_v1'
    local['version']=4
    with pytest.raises(ValueError,match='RENDER_STATE_CHANGED'):pdf_render_context(local,{})
