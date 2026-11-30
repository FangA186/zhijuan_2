import hashlib
import pytest
from services.template_search.originality_ocr import saved_ocr_text


def fixture():
    return {'complete':True,'assets':[{'role':'original','sha256':hashlib.sha256(b'pdf').hexdigest()}],
        'pages':[{'page':1}],'reference_layout':{'pages':[{'page':1,'elements':[]}]},
        'segments':[{'kind':'text','page':1,'text':'原题仅用于服务端原创性比较'}]}


def test_saved_ocr_text_requires_exact_original_and_complete_pages():
    b=fixture();assert '原题' in saved_ocr_text(b,[('a.pdf',b'pdf')])
    with pytest.raises(ValueError):saved_ocr_text(b,[('a.pdf',b'other')])
    b['segments']=[]
    with pytest.raises(ValueError):saved_ocr_text(b,[('a.pdf',b'pdf')])
