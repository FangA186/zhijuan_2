import unittest
from docx import Document
from services.draft_first.template_choice_layout import configure_reference_options
from services.draft_first.choice_layout import render_options


class ReferenceChoiceColumnsTests(unittest.TestCase):
    def configured(self, lines):
        d=Document();blocks={str(i):d.add_paragraph(t)._p for i,t in enumerate(lines)}
        plan={'source_blocks':[{'block_id':k,'role':'replaced_content'} for k in blocks]}
        configure_reference_options(d,blocks,plan,{'body':{'family':'Noto Sans CJK SC','size_pt':10,'bold':False}})
        return d

    def test_repeated_two_column_source_rows(self):
        d=self.configured(['A．甲\tB．乙','C．丙\tD．丁'])
        self.assertEqual(d._reference_option_columns,2)
        nodes=[{'node_id':str(i),'parent_id':'q','kind':'option','order':i,'number_label':chr(65+i),'text':'当前公开选项'} for i in range(4)]
        self.assertTrue(render_options(d,{'nodes':nodes},{'node_id':'q'},columns=d._reference_option_columns))
        self.assertEqual(len(d.tables[0].columns),2)
        self.assertEqual(len(d.tables[0].rows),2)
        self.assertTrue(all(c.paragraphs[0].paragraph_format.keep_with_next is False
                            for c in d.tables[0].rows[-1].cells))
        text=''.join(c.text for row in d.tables[0].rows for c in row.cells)
        self.assertEqual(text.count('当前公开选项'),4)
        self.assertNotIn('甲',text)
        self.assertEqual(len(d.tables[0]._tbl.xpath('.//w:bookmarkStart')),4)

    def test_question_spacing_uses_repeated_source_evidence(self):
        from docx.shared import Pt
        d=Document();blocks={}
        for i in range(3):
            p=d.add_paragraph(str(i+1)+'．源题干')
            p.paragraph_format.space_after=Pt(1)
            blocks[str(i)]=p._p
        plan={'source_blocks':[{'block_id':k,'role':'replaced_content'} for k in blocks]}
        configure_reference_options(d,blocks,plan,{'body':{}})
        from docx.oxml.ns import qn
        self.assertEqual(d._reference_question_spacing.get(qn('w:after')),'20')

    def test_single_or_conflicting_or_prose_rows_do_not_infer_layout(self):
        for lines in [['A．甲\tB．乙'],['A．甲\tB．乙','A．甲\tB．乙\tC．丙\tD．丁'],['学校\t姓名','班级\t考号']]:
            self.assertFalse(hasattr(self.configured(lines),'_reference_option_columns'))


if __name__=='__main__':unittest.main()
