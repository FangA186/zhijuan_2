import io
from pypdf import PdfWriter
import pytest
from services.reference_layout.pdf_ocr import add_scanned_pdf_candidates, rows_to_elements


def test_ocr_pixels_are_mapped_to_pdf_points_without_becoming_approved():
    rows = [{'text':'1. 新题', 'confidence':0.97, 'bbox':[0.1,0.7,0.5,0.1]}]
    item = rows_to_elements(rows, 2, 600, 800)[0]
    assert item['bbox'] == pytest.approx({'x':60, 'y':160, 'width':300, 'height':80})
    assert item['number_label_candidate'] == '1'
    assert item['role'] == 'unknown' and item['handwriting_status'] == 'unknown'
    assert item['fixed_text'] is None and not item['editable']


def test_existing_text_is_preserved_and_only_empty_pages_are_ocrd():
    doc=PdfWriter();doc.add_blank_page(width=600,height=800);doc.add_blank_page(width=600,height=800)
    buf=io.BytesIO();doc.write(buf)
    pages=[{'elements':[{'id':'existing'}]}, {'elements':[]}];calls=[]
    def recognize(png, remaining):
        calls.append(remaining)
        return {'orientations':[{'rotation':0,'text':[{'text':'2. 题目','confidence':0.95,'bbox':[0.1,0.5,0.2,0.1]}]}]}
    issues=add_scanned_pdf_candidates(buf.getvalue(),pages,recognize=recognize,render=lambda *_: b'png')
    assert len(calls)==1 and pages[0]['elements']==[{'id':'existing'}]
    assert pages[1]['elements'][0]['page']==2
    assert issues[0]['code']=='PDF_OCR_REVIEW_REQUIRED'


def test_invalid_geometry_and_ocr_failure_never_produce_valid_candidates():
    with pytest.raises(ValueError):
        rows_to_elements([{'text':'x','confidence':1,'bbox':[0,0,2,1]}],1,600,800)
    doc=PdfWriter();doc.add_blank_page(width=600,height=800)
    buf=io.BytesIO();doc.write(buf);pages=[{'elements':[]}]
    issues=add_scanned_pdf_candidates(buf.getvalue(),pages,recognize=lambda *_: {},render=lambda *_: b'png')
    assert not pages[0]['elements']
    assert issues[0]['code']=='PDF_OCR_UNAVAILABLE'
