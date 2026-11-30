import json
from pathlib import Path
from unittest import TestCase
from docx import Document
from services.draft_first.template_grid import render_grid, validate_answer_frames
from services.draft_first.template_inventory import template_inventory


class Grid(TestCase):
    def test_source_grid_cannot_be_discarded_when_current_writing_needs_it(self):
        raw=Path('acceptance-runs/draft-reference-layout-independent-20261101/reference.docx').read_bytes()
        inv=template_inventory(raw)
        content={'nodes':[{'node_id':'a','kind':'answer_space','text':'\n'.join(['___']*24)}]}
        proposal={'source_blocks':[{'block_id':b['block_id'],'role':'discard'} for b in inv['blocks']], 'answer_frames':[]}
        with self.assertRaisesRegex(ValueError,'必须绑定原网格'):
            validate_answer_frames(content,proposal,inv)

    def test_real_writing_grid_keeps_24_rows_and_removes_old_count(self):
        source=Document('acceptance-runs/draft-reference-layout-independent-20261101/reference.docx')
        doc=Document();node={'node_id':'new-writing','text':'作答区不少于400字\n'+'\n'.join(['_'*80]*24)}
        self.assertTrue(render_grid(doc,node,source.element.body[84]))
        self.assertEqual(len(doc.tables[0].rows),48)
        self.assertEqual(len(doc.tables[0].columns),20)
        self.assertNotIn('450',''.join(doc.element.xpath('//w:t/text()')))
        self.assertIn('400',''.join(doc.element.xpath('//w:t/text()')))

    def test_question_text_table_cannot_be_retained_as_blank_grid(self):
        source=Path('acceptance-runs/draft-reference-layout-independent-20261101/reference.docx').read_bytes()
        inv=template_inventory(source)
        content={'nodes':[{'node_id':'a','kind':'answer_space','text':'___'}]}
        proposal={'source_blocks':[{'block_id':'b4','role':'answer_frame'}],
                  'answer_frames':[{'node_id':'a','block_id':'b4'}]}
        with self.assertRaisesRegex(ValueError,'源题目文字'):
            validate_answer_frames(content,proposal,inv)
