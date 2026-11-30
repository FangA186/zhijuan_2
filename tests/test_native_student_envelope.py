from io import BytesIO
from zipfile import ZipFile
import pytest
from lxml import etree as E
from services.reference_layout.native_model import NS
from services.reference_layout.native_student_envelope import student_envelope, remove_appendix
from services.reference_layout.native_selectors import render_selector
from services.reference_layout.native_section_captions import verified_writing_caption
from services.reference_layout.native_semantics_public import semantic_text_matches
from services.reference_layout.native_visible_anchors import repair_off_page_pictures, WP


def fixture():
    root=E.fromstring(f'<w:document xmlns:w="{NS["w"]}"><w:body><w:p><w:r><w:t>1. Stem</w:t></w:r></w:p><w:p><w:r><w:t>试卷分析：</w:t></w:r></w:p><w:p><w:r><w:t>Teacher only</w:t></w:r></w:p><w:sectPr/></w:body></w:document>')
    paragraphs={f'xml-p{i}':p for i,p in enumerate(root.findall('.//w:p',NS),1)}
    manifest={'entries':[{'paragraph_id':pid,'selectors':[f'q1/prompt/{i}'],'images':{}}
                         for i,pid in enumerate(paragraphs)]}
    structure={'sections':[{'questions':[{'id':'q1'}]}]}
    return root,paragraphs,manifest,structure


def test_explicit_appendix_removed_only_after_all_questions_are_covered():
    root,ps,m,s=fixture();excluded=student_envelope(root,ps,m,s)
    assert excluded=={'xml-p2','xml-p3'}
    remove_appendix(root,ps,excluded)
    assert root.xpath('//w:t/text()',namespaces=NS)==['1. Stem']
    assert root.find('.//w:sectPr',NS) is not None


@pytest.mark.parametrize('invalid',['late_question','late_option','late_image'])
def test_appendix_cannot_hide_required_content(invalid):
    root,ps,m,s=fixture()
    if invalid=='late_question': s['sections'][0]['questions'].append({'id':'q2'})
    elif invalid=='late_option':m['entries'][2]['selectors']=['q1/option/A/0']
    else:m['entries'][2]['images']={'rId1':'q1/prompt/3'}
    with pytest.raises(ValueError,match='COVERAGE_UNPROVEN'):student_envelope(root,ps,m,s)


def test_option_time_abbreviation_does_not_consume_letter_label():
    assert render_selector('A. At 9 a.m.','q14/option/A/0',lambda s,k:'All similar.')=='A. All similar.'


def test_cloze_options_keep_printed_number_and_letter():
    assert render_selector('(     ) 36. A. song','q36/option/A/0',lambda s,k:'takes part',{'q36':'36.'})=='(     ) 36. A. takes part'
    with pytest.raises(ValueError,match='LABEL_MISMATCH'):
        render_selector('( ) 37. A. song','q36/option/A/0',lambda s,k:'x',{'q36':'36.'})


def test_translation_contract_rejects_comparison():
    requirement={'role':'question_stem','required_task':'translation','max_characters':30}
    assert not semantic_text_matches('Compare them.',requirement)
    assert semantic_text_matches('译：He helps new members.',requirement)


def test_standalone_writing_score_requires_frozen_proof():
    structure={'sections':[{'questions':[{'kind':'essay','score_x100':1500}]}]}
    assert verified_writing_caption('书面表达（15分）',structure)=='书面表达（15分）'
    with pytest.raises(ValueError,match='SCORE_UNPROVEN'):verified_writing_caption('书面表达（20分）',structure)


def test_off_page_picture_repair_preserves_image_and_geometry():
    xml=f'<w:document xmlns:w="{NS["w"]}" xmlns:wp="{WP}" xmlns:a="{NS["a"]}"><w:body><w:p><w:r><w:drawing><wp:anchor><wp:positionH relativeFrom="page"><wp:posOffset>99999999</wp:posOffset></wp:positionH><wp:extent cx="500" cy="600"/><wp:docPr id="1"/><a:graphic/></wp:anchor></w:drawing></w:r></w:p><w:sectPr><w:pgSz w:w="11906" w:h="16838"/></w:sectPr></w:body></w:document>'
    stream=BytesIO()
    with ZipFile(stream,'w') as z:
        z.writestr('word/document.xml',xml);z.writestr('word/media/image.png',b'unchanged')
    data,report=repair_off_page_pictures(stream.getvalue());assert len(report)==1
    with ZipFile(BytesIO(data)) as z:
        assert z.read('word/media/image.png')==b'unchanged'
        root=E.fromstring(z.read('word/document.xml'))
        assert root.find('.//{'+WP+'}inline/{'+WP+'}extent').get('cx')=='500'
        assert root.find('.//w:pgSz',NS).get('{'+NS['w']+'}w')=='11906'
    assert repair_off_page_pictures(data)==(data,[])
