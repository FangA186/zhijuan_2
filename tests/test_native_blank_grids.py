"""Writing-space geometry cannot silently retain source text or become solved pictures."""
from io import BytesIO
from PIL import Image,ImageDraw
from services.reference_layout.native_blank_grids import prove_blank_grid,render_blank_grid,hanzi_grid_spec
from services.reference_layout.native_text_formats import source_text_format,matches_format


def test_blank_grid_recognition_rejects_text_inside_cells():
    image=Image.new('RGB',(102,102),'white');draw=ImageDraw.Draw(image)
    for at in [1,50,100]:draw.line((1,at,100,at),fill='gray');draw.line((at,1,at,100),fill='gray')
    out=BytesIO();image.save(out,'PNG');proof=prove_blank_grid(out.getvalue())
    assert proof['kind']=='hanzi' and proof['columns']==1
    assert Image.open(BytesIO(render_blank_grid(proof))).size==(102,102)
    draw.text((15,15),'A',fill='black');out=BytesIO();image.save(out,'PNG')
    assert prove_blank_grid(out.getvalue()) is None


def test_script_formats_preserve_pinyin_and_hanzi_slots():
    assert source_text_format('1．bā')=={'kind':'pinyin_token'}
    assert matches_format('mù',{'kind':'pinyin_token'})
    assert not matches_format('看图写字',{'kind':'pinyin_token'})
    assert matches_format('日',{'kind':'single_hanzi'})
    assert not matches_format('👤',{'kind':'single_hanzi'})
    assert not matches_format('汉字',{'kind':'single_hanzi'})
    assert matches_format('b p m',{'kind':'pinyin_sequence','count':3})
    assert not matches_format('b p m f',{'kind':'pinyin_sequence','count':3})
    assert all(e['type']=='line' for e in hanzi_grid_spec()['elements'])
