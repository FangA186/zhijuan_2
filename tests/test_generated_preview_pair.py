"""Word preview must belong to its current output pair, not the first historical PDF."""
import copy
from services.workbench.generated_file_projection import generated_pdf_for_word
from services.workbench.generated_file_identity import generated_file_identity
from tests.test_generated_native_draft_projection import fixture


def pair():
    pdf,data,job=fixture()
    word=copy.deepcopy(pdf)
    word['media_type']='application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    for item,ext in ((pdf,'pdf'),(word,'docx')):
        item['id'],item['content_sha256']=generated_file_identity('job','student',ext,ext.encode())
        data['state']['workflow']['render_fit_report']['student_'+ext+'_sha256']=item['content_sha256']
    return word,pdf,data,job


def test_historical_first_pdf_is_never_selected():
    word,pdf,data,job=pair();old=copy.deepcopy(pdf)
    old['id'],old['content_sha256']=generated_file_identity('job','student','pdf',b'old')
    old['status']='STALE';data['files']=[old,word,pdf]
    assert generated_pdf_for_word(word,data,job)==pdf


def test_ready_but_wrong_content_is_not_selected():
    word,pdf,data,job=pair()
    pdf['id'],pdf['content_sha256']=generated_file_identity('job','student','pdf',b'old')
    data['files']=[pdf,word]
    assert generated_pdf_for_word(word,data,job) is None


def test_other_audience_revision_or_session_never_pairs():
    for key,value in [('audience','teacher'),('version',99),('session_id','other')]:
        word,pdf,data,job=pair();pdf[key]=value;data['files']=[pdf,word]
        assert generated_pdf_for_word(word,data,job) is None


def test_stale_word_has_no_preview_and_ambiguity_rejects():
    word,pdf,data,job=pair();data['files']=[pdf,copy.deepcopy(pdf),word]
    assert generated_pdf_for_word(word,data,job) is None
    data['files']=[pdf,word];word['status']='STALE'
    assert generated_pdf_for_word(word,data,job) is None
