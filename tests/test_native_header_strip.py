"""Only fully covered finite system-strip imagery may survive header sanitizing."""
from io import BytesIO
from unittest.mock import patch
from PIL import Image,ImageDraw
import pytest
from services.reference_layout.native_header_strip import prove_strip,strip_glyph_image,LABEL


def synthetic(extra=False):
    im=Image.new('RGB',(120,900),'white');draw=ImageDraw.Draw(im)
    for y in range(0,900,12):draw.rectangle((105,y,107,y+5),fill='black')
    for i in range(8):draw.rectangle((65,300+i*30,80,315+i*30),fill='black')
    if extra:draw.rectangle((10,20,25,35),fill='black')
    b=BytesIO();im.save(b,'PNG');return b.getvalue()


def test_all_eight_source_glyphs_are_required_before_ocr():
    assert strip_glyph_image(synthetic()).startswith(b'\x89PNG')
    with pytest.raises(ValueError,match='GLYPH_COUNT'):strip_glyph_image(synthetic(True))


def test_nonpublic_text_or_empty_recognition_rejected():
    for text in ['密封线内答案甲乙','',LABEL+'答案']:
        prove_strip.cache_clear()
        with patch('services.reference_layout.image_vision._run',return_value={'orientations':[{'rotation':0,'text':[{'text':text}]}]}):
            with pytest.raises(ValueError,match='TEXT_UNPROVEN'):prove_strip(synthetic())


def test_exact_public_label_requires_geometry_and_correct_orientation():
    prove_strip.cache_clear()
    with patch('services.reference_layout.image_vision._run',return_value={'orientations':[{'rotation':0,'text':[{'text':LABEL}]}]}):
        assert prove_strip(synthetic()) is True
    prove_strip.cache_clear()
    with patch('services.reference_layout.image_vision._run',return_value={'orientations':[{'rotation':90,'text':[{'text':LABEL}]}]}):
        with pytest.raises(ValueError,match='RECOGNITION_FAILED'):prove_strip(synthetic())
    prove_strip.cache_clear()
