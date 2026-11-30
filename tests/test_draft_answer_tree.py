"""Answer sheets must cover every answerable node regardless of container depth."""
from copy import deepcopy
from io import BytesIO
import unittest
from unittest.mock import patch
from docx import Document
from services.draft_first.render_student import answer_sheet_docx
from services.draft_first.docx_helpers import node_bookmark
from tests.test_draft_render import content


def node(identity, kind, parent, order=0, text='', number=None):
    return dict(node_id=identity, kind=kind, parent_id=parent, order=order,
                number_label=number, text=text, asset=None, source_refs=[])


def render(paper, scoring=None):
    return Document(BytesIO(answer_sheet_docx(paper, {}, scoring, {}, None, confirmed=True)))


class AnswerTreeTests(unittest.TestCase):
    def test_arbitrary_valid_container_depth_preserves_question(self):
        for kinds in [('shared_material',), ('section',), ('section','section','shared_material')]:
            with self.subTest(kinds=kinds):
                paper=content();parent='s1'
                for i,kind in enumerate(kinds):
                    identity=f'g{i}';paper['nodes'].append(node(identity,kind,parent,text='容器'));parent=identity
                next(n for n in paper['nodes'] if n['node_id']=='q1')['parent_id']=parent
                doc=render(paper);names=doc._element.xpath('//w:bookmarkStart/@w:name')
                self.assertEqual(names.count(node_bookmark('q1')),1)
                self.assertIn('A. 选项一','\n'.join(p.text for p in doc.paragraphs))

    def test_compound_under_shared_material_keeps_options_separate(self):
        paper=content();paper['nodes']=[n for n in paper['nodes'] if n['node_id'] in ('s1','q1')]
        paper['nodes'][1]['parent_id']='material'
        paper['nodes'] += [node('material','shared_material','s1'),
            node('sub1','subquestion','q1',0,'第一小问','1(1)'),
            node('sub2','subquestion','q1',1,'第二小问','1(2)'),
            node('o1','option','sub1',0,'A. 第一选项'),node('o2','option','sub2',0,'B. 第二选项')]
        doc=render(paper);texts=[p.text for p in doc.paragraphs]
        option_lines=[t for t in texts if t.startswith('选项：')]
        self.assertEqual(option_lines,['选项：A. 第一选项','选项：B. 第二选项'])
        names=doc._element.xpath('//w:bookmarkStart/@w:name')
        for identity in ['q1','sub1','sub2']:self.assertEqual(names.count(node_bookmark(identity)),1)
        self.assertEqual(texts.count('作答：________________'),2)

    def test_tree_order_not_flat_storage_order(self):
        paper=content();paper['nodes'] += [node('s2','section',None,1),node('q2','question','s2',0,'第二题','2')]
        paper['nodes'].reverse();text='\n'.join(p.text for p in render(paper).paragraphs)
        self.assertLess(text.index('第1题'),text.index('第2题'))

    def test_nested_question_inside_shared_material_is_not_skipped(self):
        paper=content();paper['nodes'] += [node('m','shared_material','q1',3),node('q2','question','m',0,'追加题','2')]
        doc=render(paper);names=doc._element.xpath('//w:bookmarkStart/@w:name')
        self.assertIn(node_bookmark('q1'),names);self.assertIn(node_bookmark('q2'),names)

    def test_invalid_orphan_refuses_export(self):
        paper=content();paper['nodes'][1]['parent_id']='missing'
        with self.assertRaises(ValueError):render(paper)

    def test_missing_rendered_question_refuses_export(self):
        with patch('services.draft_first.render_student._answer_block',return_value=None):
            with self.assertRaisesRegex(ValueError,'答题卡.*遗漏'):render(content())

    def test_independent_score_once(self):
        paper=content();paper['nodes'].append(node('writing','paragraph','s1',1,'书写评价'))
        scoring={'items':[dict(kind='independent',owner_node_ids=['writing'],points_x100=200,status='KNOWN')]}
        text='\n'.join(p.text for p in render(paper,scoring).paragraphs)
        self.assertEqual(text.count('独立评分栏：书写评价（2分）'),1)
