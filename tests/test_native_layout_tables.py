"""Layout containers need printed question evidence; data grids remain semantic."""
from io import BytesIO
from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from services.reference_layout.native_layout_tables import layout_table as _layout_table
from lxml import etree as ET
def layout_table(table): return _layout_table(ET.fromstring(ET.tostring(table)))
from services.reference_layout.native_semantics import source_facts


def test_one_row_numbered_question_columns_are_layout():
    d=Document();t=d.add_table(rows=1,cols=2)
    t.cell(0,0).text='1．下列图形中，是轴对称图形的是（ ）'
    t.cell(0,1).text='2．下列条件中，不能作出唯一三角形的是（ ）'
    assert layout_table(t._tbl)
    out=BytesIO();d.save(out)
    assert all(f['table_coordinates'] is None for f in source_facts(out.getvalue()).values())


def test_data_cells_decimals_and_multiline_grids_reject():
    for texts in [('时间','速度'),('1.23','2.34'),('1．下列图形中，是轴对称图形的是（ ）','统计结果')]:
        d=Document();t=d.add_table(rows=1,cols=2)
        for c,v in zip(t.rows[0].cells,texts):c.text=v
        assert not layout_table(t._tbl)
    t.add_row();assert not layout_table(t._tbl)


def test_visible_borders_are_not_implicitly_removed():
    d=Document();t=d.add_table(rows=1,cols=2)
    for c in t.rows[0].cells:c.text='1．下列图形中，是轴对称图形的是（ ）'
    borders=OxmlElement('w:tblBorders');line=OxmlElement('w:bottom');line.set(qn('w:val'),'single');borders.append(line);t._tbl.tblPr.append(borders)
    assert not layout_table(t._tbl)


def test_frozen_v2_keeps_old_table_semantics():
    d=Document();t=d.add_table(rows=1,cols=2)
    for c in t.rows[0].cells:c.text='1．下列图形中，是轴对称图形的是（ ）'
    out=BytesIO();d.save(out)
    assert any(f['table_coordinates'] is not None for f in source_facts(out.getvalue(),version=2).values())
