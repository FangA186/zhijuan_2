"""Repeated frame identifiers require unchanged ink and unique physical anchors."""
from io import BytesIO
import pytest
from PIL import Image
from docx import Document
from docx.shared import Inches
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_model import NS
from services.reference_layout.native_source_flow_probe import make_flow_probe
from services.reference_layout.native_image_probe import matching_source_frame,image_annotations
from services.reference_layout.native_flow_alignment import _table_follows


def test_equal_size_frames_have_separate_occurrence_ids_without_changing_picture_xml():
    im=BytesIO();Image.new('RGB',(20,20),'black').save(im,'PNG')
    doc=Document()
    for _ in range(2):doc.add_paragraph().add_run().add_picture(BytesIO(im.getvalue()),width=Inches(.3))
    raw=BytesIO();doc.save(raw);files,root=package(raw.getvalue())
    probe,_=make_flow_probe(raw.getvalue(),['xml-p1','xml-p2']);updated,after=package(probe)
    assert root.xpath('//a:blip/@r:embed',namespaces=NS)==after.xpath('//a:blip/@r:embed',namespaces=NS)
    assert len(after.findall('.//a:hlinkClick',NS))==2
    assert b'urn:zhijuan-image-flow:xml-p1:0' in updated['word/_rels/document.xml.rels']
    assert b'urn:zhijuan-image-flow:xml-p2:0' in updated['word/_rels/document.xml.rels']
    assert {k:v for k,v in files.items() if k.startswith('word/media/')}=={k:v for k,v in updated.items() if k.startswith('word/media/')}
    with pytest.raises(ValueError,match='EXISTING_LINK'):make_flow_probe(probe,['xml-p1','xml-p2'])


def test_ambiguous_or_missing_image_position_never_selects_arbitrary_frame():
    frame={'paragraph_id':'xml-p2','relationship_id':'rId2'}
    anchor={'paragraph_id':'xml-p2','frame_ordinal':0,'page':0,'bounds':[10,20,30,40]}
    proof={'source_frames':[{'paragraph_id':'xml-p1'},frame],'source_pdf_image_anchors':[anchor]}
    assert matching_source_frame([10,20,30,40],0,proof)['relationship_id']=='rId2'
    assert matching_source_frame([10,20,30,40],1,proof) is None
    proof['source_pdf_image_anchors'].append(dict(anchor))
    assert matching_source_frame([10,20,30,40],0,proof) is None


def test_table_spacing_requires_uniform_translation_and_direct_adjacency():
    doc=Document();doc.add_paragraph('before');table=doc.add_table(rows=2,cols=1)
    table.cell(0,0).text='one';table.cell(1,0).text='two';doc.add_paragraph('after')
    out=BytesIO();doc.save(out);_,root=package(out.getvalue())
    nodes=root.findall('.//w:p',NS);targets=dict(zip(['a','b','c','d'],nodes))
    before={k:{'first_top':100,'first_flow':[0,0]} for k in targets}
    actual={k:{'first_top':105,'first_flow':[0,0]} for k in targets}
    assert _table_follows(nodes[0],nodes[1],targets,before,actual,(0,0),5,0)
    actual['c']['first_top']=108
    assert not _table_follows(nodes[0],nodes[1],targets,before,actual,(0,0),5,0)
    actual['c']['first_top']=105;actual['c']['first_flow']=[1,0]
    assert not _table_follows(nodes[0],nodes[1],targets,before,actual,(0,0),5,0)
    assert not _table_follows(nodes[3],nodes[1],targets,before,actual,(0,0),5,0)


def test_short_first_annotation_requires_two_independent_equal_full_line_bands():
    from services.reference_layout.native_probe_runs import clipped_first_band_count
    boxes=[[0,317.154,30,334.904],[0,296.254,30,317.154],[0,275.354,30,296.254]]
    assert clipped_first_band_count(boxes)==3
    assert clipped_first_band_count(boxes[:2]) is None
    assert clipped_first_band_count([[0,310,30,350],*boxes[1:]]) is None
    assert clipped_first_band_count([boxes[0],[0,298,30,317.154],boxes[2]]) is None
    assert clipped_first_band_count([boxes[0],boxes[1],[0,274,30,295]]) is None


def test_adjacent_cell_paragraphs_restore_measured_positive_gap_without_changing_text():
    from services.reference_layout.native_flow_alignment import align_question_starts
    doc=Document();cell=doc.add_table(rows=1,cols=1).cell(0,0)
    cell.text='parent';cell.add_paragraph('child')
    from docx.shared import Pt
    for paragraph in cell.paragraphs:paragraph.paragraph_format.space_after=Pt(0)
    out=BytesIO();doc.save(out);raw=out.getvalue()
    before={p:{'first_top':top,'first_flow':[0,0],'last_flow':[0,0],'flow_count':1} for p,top in [('a',100),('b',80)]}
    actual={p:dict(f) for p,f in before.items()};actual['b']['first_top']=81.5
    regions=[{'paragraph_ids':['a']},{'paragraph_ids':['b']}]
    fixed,_,report=align_question_starts(raw,before,actual,regions,['a','b'],lambda _:before)
    assert report['failures']==[] and report['corrections'][0]['added_flow_twips']==30
    _,root=package(fixed);assert root.xpath('//w:t/text()',namespaces=NS)==['parent','child']
    assert root.find('.//w:p/w:pPr/w:spacing',NS).get('{'+NS['w']+'}after')=='30'
