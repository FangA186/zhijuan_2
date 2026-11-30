"""Public table-footer grammar rejects question text, fields and external relations."""
from docx import Document
from docx.shared import Inches
from lxml import etree as ET
from services.reference_layout.native_model import q,NS
from services.reference_layout.native_table_footer import rebuild_public_table_footer


def footer():
    d=Document();f=d.sections[0].footer
    t=f.add_table(rows=1,cols=4,width=Inches(8))
    t.cell(1-1,1).text='初二数学试卷第 1 页（共 8 页）'
    t.cell(0,3).text='初二数学试卷第 2 页（共 8 页）'
    return f._element


def test_public_table_geometry_preserved_but_source_grade_is_not_carried():
    f=footer();grid=ET.tostring(f.find('.//w:tblGrid',NS));assert rebuild_public_table_footer(f)
    assert ET.tostring(f.find('.//w:tblGrid',NS))==grid
    assert ''.join(f.xpath('.//w:t/text()'))=='数学试卷第 1 页（共 8 页）数学试卷第 2 页（共 8 页）'


def test_other_text_and_inconsistent_page_captions_are_not_admitted():
    for value in ['答案：3','初二数学试卷第 2 页（共 9 页）','初二数学试卷第 3 页（共 8 页）']:
        f=footer();f.findall('.//w:t',NS)[-1].text=value;assert not rebuild_public_table_footer(f)
    f=footer();ET.SubElement(f,q('fldSimple'),{q('instr'):'PAGE'});assert not rebuild_public_table_footer(f)
