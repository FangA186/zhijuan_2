"""Public margin proofs remain occurrence-bound and cannot hide arbitrary images."""
from unittest.mock import patch
from services.workbench.native_public_margins import compile_public_margins
from services.reference_layout.native_margin_render import render_public_margin
from services.reference_layout.native_hatched_margin import prove_hatched_margin
from services.reference_layout.native_identity_margin import prove_identity_margin
from PIL import Image,ImageDraw
from io import BytesIO
import pytest


def png(draw=None):
    im=Image.new('RGB',(320,1520),'white')
    if draw:draw(ImageDraw.Draw(im))
    out=BytesIO();im.save(out,'PNG');return out.getvalue()


def test_forged_system_context_is_rejected_without_independent_source_proof():
    bindings=[{'paragraph_id':'xml-p1','images':{'rId1':'context/public_margin/xml-p1/rId1'}}]
    with patch('services.workbench.native_public_margins.public_margin_images',return_value=[]):
        with pytest.raises(ValueError,match='SOURCE_CHANGED'):compile_public_margins(b'x',bindings)


def test_exact_occurrence_not_just_same_image_name_is_required():
    proof={'paragraph_id':'xml-p2','relationship_id':'rId1','selector':'context/public_margin/xml-p2/rId1'}
    with patch('services.workbench.native_public_margins.public_margin_images',return_value=[proof]):
        with pytest.raises(ValueError):compile_public_margins(b'x',[{'paragraph_id':'xml-p1','images':{'rId1':proof['selector']}}])
        assert compile_public_margins(b'x',[{'paragraph_id':'xml-p2','images':{'rId1':proof['selector']}}])==[proof]


def test_blank_or_question_art_cannot_be_classified_as_public_margin():
    for data in [png(),png(lambda d:d.text((30,500),'Answer A; Q1',fill='black'))]:
        for proof in [prove_hatched_margin,prove_identity_margin]:
            with pytest.raises(ValueError):proof(data)


def test_renderer_rebuilds_only_proved_geometry_without_source_pixels():
    proof={'kind':'public_hatched_binding','width_px':320,'height_px':1520,'label':'',
        'label_boxes':[],'dash_boxes':[[286,25,289,31]],'hatch_boxes':[[34,45,56,63]]}
    raw=render_public_margin(proof);im=Image.open(BytesIO(raw))
    assert im.size==(320,1520)
    assert im.getpixel((287,27))!=(255,255,255)
    assert im.getpixel((150,700))==(255,255,255)
