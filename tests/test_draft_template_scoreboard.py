"""Real score-plan regressions: independent writing and non-additive subtotals."""
import json
from pathlib import Path
from io import BytesIO
from unittest import TestCase
from docx import Document
from docx.oxml.ns import qn
from services.draft_first.template_scoreboard import section_totals, score_table


class Scoreboard(TestCase):
    def test_nested_independent_writing_has_its_own_short_column(self):
        from services.draft_first.template_scoreboard import score_columns
        content={'nodes':[
            {'node_id':'s','kind':'section','parent_id':None,'order':0,'number_label':'八','text':'笔下生花 从下面两个题目中任选一题完成习作'},
            {'node_id':'q','kind':'question','parent_id':'s','text':'习作'},
            {'node_id':'p','kind':'paragraph','parent_id':'q','text':'书写规范，卷面整洁'}]}
        scoring={'items':[
            {'kind':'question','owner_node_ids':['q'],'points_x100':9800,'status':'KNOWN'},
            {'kind':'independent','owner_node_ids':['p'],'points_x100':200,'status':'KNOWN'}]}
        self.assertEqual(score_columns(content,scoring,[content['nodes'][0]]),[('八',9800),('书写',200)])

    def test_real_total_is_100_with_independent_writing_once(self):
        paper=json.loads(Path('acceptance-runs/draft-reference-layout-independent-20261101/live-paper.json').read_text())
        totals=section_totals(paper['content'],paper['scoring'])
        self.assertEqual(sum(totals.values()),10000)
        writing=next(n for n in paper['content']['nodes'] if n['kind']=='section' and n['text']=='书写')
        self.assertEqual(totals[writing['node_id']],200)

    def test_dynamic_native_score_columns_and_unscored_blank(self):
        paper=json.loads(Path('acceptance-runs/draft-reference-layout-independent-20261101/live-paper.json').read_text())
        source=Document('acceptance-runs/draft-reference-layout-independent-20261101/reference.docx')
        table=source.tables[0]._tbl
        for confirmed in [False,True]:
            generated=score_table(table,source,paper['content'],paper['scoring'],confirmed=confirmed)
            text=''.join(generated.xpath('.//w:t/text()'))
            self.assertEqual(len(generated.findall(qn('w:tr'))[0].findall(qn('w:tc'))),12)
            if confirmed:
                self.assertIn('100',text);self.assertIn('书写',text)
                self.assertEqual(len(generated.findall(qn('w:tr'))),3)
            else:self.assertNotIn('分）',text)

    def test_unknown_score_is_not_zero(self):
        content={'nodes':[{'node_id':'s','parent_id':None,'kind':'section'}, {'node_id':'q','parent_id':'s','kind':'question'}]}
        scoring={'items':[{'kind':'question','owner_node_ids':['q'],'status':'UNRESOLVED','points_x100':None}]}
        self.assertIsNone(section_totals(content,scoring)['s'])

    def test_confirmed_unscored_does_not_print_fake_zero_scores(self):
        paper=json.loads(Path('acceptance-runs/draft-reference-layout-independent-20261101/live-paper.json').read_text())
        source=Document('acceptance-runs/draft-reference-layout-independent-20261101/reference.docx')
        output=score_table(source.tables[0]._tbl,source,paper['content'],{'status':'NOT_APPLICABLE','items':[]},confirmed=True)
        self.assertNotIn('0分',''.join(output.xpath('.//w:t/text()')))
