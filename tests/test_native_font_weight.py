"""Explicit OOXML false is not enabled bold; emphasized new spans stay explicit."""
from lxml import etree as ET
import pytest
from services.reference_layout.native_model import q,NS
from services.reference_layout.native_text import fill_paragraph


def paragraph(value):
    p=ET.Element(q('p'));r=ET.SubElement(p,q('r'));pr=ET.SubElement(r,q('rPr'))
    ET.SubElement(pr,q('sz'),{q('val'):'20'})
    if value!='absent':
        b=ET.SubElement(pr,q('b'))
        if value is not None:b.set(q('val'),value)
    ET.SubElement(r,q('t')).text='原卷普通文字';return p


@pytest.mark.parametrize('value',['0','false','off'])
def test_false_weight_survives_replacement_and_overrides_inherited_bold(value):
    p=paragraph(value);fill_paragraph(p,['新学生题面'])
    assert p.find('w:r/w:rPr/w:b',NS).get(q('val'))=='0'
    assert p.find('w:r/w:rPr/w:sz',NS).get(q('val'))=='20'


@pytest.mark.parametrize('value',[None,'1','true','on'])
def test_true_weight_is_preserved(value):
    p=paragraph(value);fill_paragraph(p,['新标题'])
    assert p.find('w:r/w:rPr/w:b',NS) is not None
    assert p.find('w:r/w:rPr/w:b',NS).get(q('val')) is None


def test_absence_does_not_invent_bold_and_new_emphasis_overrides_false():
    p=paragraph('absent');fill_paragraph(p,['新题面']);assert p.find('w:r/w:rPr/w:b',NS) is None
    p=paragraph('0');fill_paragraph(p,['请选择【错误】选项'])
    values=[r.find('w:rPr/w:b',NS).get(q('val')) for r in p.findall('w:r',NS)]
    assert values==['0','1','0']
