"""A real fixed-frame conversion must retain all visible glyphs and page positions."""
from services.workbench.pdf_component_renderer import render_pdf_components
from services.workbench.pdf_component_binding import compile_pdf_components
from tests.test_pdf_component_binding import fixture
from tests.test_student_generation import PUBLIC
from copy import deepcopy


def test_actual_single_component_word_pdf_conversion_has_complete_public_text():
    import services.api.settings
    record,structure,payload=fixture();binding=compile_pdf_components(record,structure,payload)
    public=deepcopy(PUBLIC);public.update(local_id='q1',template_slot_id='s:slot:1',kind='fill_blank',score_x100=100,
        prompt=[{'type':'text','text':'填写____。'}],options=[],children=[])
    docx,pdf,report=render_pdf_components(binding,[public],{'title':'新试卷'},structure)
    assert docx.startswith(b'PK') and pdf.startswith(b'%PDF-')
    assert report['mechanical_pdf_validation']['status']=='PASS'
    assert report['glyph_checks'][0]['visible_characters']==report['glyph_checks'][0]['expected_characters']


def test_actual_two_page_image_and_text_frames_stay_on_their_bound_pages():
    import services.api.settings
    from services.diagram_assets import save_diagram
    from services.workbench.plan_resume_guard import digest
    record,structure,payload=fixture()
    image_box={'x':180,'y':200,'width':60,'height':60}
    record['layout']['pages'][0]['elements'].append({'id':'source-image','type':'image','bbox':image_box})
    image_row={'id':'picture','page':1,'source_ids':['source-image'],'owner':'q','component_path':'prompt/1',
        'type':'asset','bbox':image_box,'semantic_role':'diagram','label_owner_id':None,'diagram_kind':'scientific',
        'diagram_shape':{'family':'illustration','panel_count':1,'aspect_ratio':1}}
    payload['components'].append(image_row)
    second=deepcopy(record['layout']['pages'][0]);second.update(page=2,elements=[{'id':'second-line','type':'text','text':'继续填写。','bbox':{'x':10,'y':20,'width':100,'height':15}}])
    record['layout']['pages'].append(second)
    row=deepcopy(payload['components'][0]);row.update(id='second',page=2,source_ids=['second-line'],component_path='prompt/2',label_owner_id=None)
    payload['components'].append(row)
    public=deepcopy(PUBLIC);public.update(local_id='q1',template_slot_id='s:slot:1',kind='fill_blank',score_x100=100,
        prompt=[{'type':'text','text':'填写____。'},save_diagram({'kind':'scientific','family':'illustration','width':256,'height':256,'panel_count':1,
            'elements':[{'type':'ellipse','panel':0,'box':[32,32,224,224]}]}),{'type':'text','text':'继续填写。'}],options=[],children=[])
    _,_,report=render_pdf_components(compile_pdf_components(record,structure,payload),[public],{'title':'新试卷'},structure)
    assert report['page_count']==2 and len(report['image_positions'])==1
    assert report['image_positions'][0]['page']==1


def test_advance_padding_does_not_allow_ink_outside_original_frame():
    import services.api.settings
    import pytest
    from services.workbench.reference_layout_errors import LayoutRenderError
    record,structure,payload=fixture()
    public=deepcopy(PUBLIC);public.update(local_id='q1',template_slot_id='s:slot:1',kind='fill_blank',score_x100=100,
        prompt=[{'type':'text','text':'填写'+('测'*40)}],options=[],children=[])
    with pytest.raises(LayoutRenderError) as error:
        render_pdf_components(compile_pdf_components(record,structure,payload),[public],{'title':'新试卷'},structure)
    assert any(i['code'] in {'PDF_COMPONENT_INK_OUTSIDE_FRAME','PDF_COMPONENT_TEXT_MISSING_OR_CHANGED',
        'PDF_COMPONENT_UNOWNED_TEXT'} for i in error.value.fit_report['issues'])
