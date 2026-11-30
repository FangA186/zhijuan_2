from unittest import TestCase
from docx import Document
from docx.shared import Cm
from docx.oxml.ns import qn
from services.draft_first.template_geometry import column_width_twips,fit_public_table


class Geometry(TestCase):
    def test_native_gutter_is_reserved_when_sizing_new_table(self):
        d=Document();s=d.sections[0];s.page_width=Cm(30);s.left_margin=Cm(2);s.right_margin=Cm(2);s.gutter=Cm(3)
        cols=s._sectPr.find(qn('w:cols'));cols.set(qn('w:num'),'2');cols.set(qn('w:space'),'720')
        expected=int((s.page_width-s.left_margin-s.right_margin-s.gutter)/635-720)//2
        self.assertEqual(column_width_twips(d),expected)
        table=d.add_table(rows=2,cols=2);fit_public_table(d,table._tbl)
        self.assertLessEqual(sum(int(w) for w in table._tbl.xpath('./w:tblGrid/w:gridCol/@w:w')),expected)
