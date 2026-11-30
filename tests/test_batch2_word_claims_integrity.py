"""Batch 2 regressions: zero dropped nodes, reading order, multi-bookmarks and 4D integrity."""
from copy import deepcopy
from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile

from docx import Document
from docx.shared import Pt
from lxml import etree as ET

from services.draft_first.docx_helpers import node_bookmark
from services.draft_first.node_bookmarks import add_bookmark
from services.draft_first.render_claims import RenderClaims
from services.draft_first.template_bookmarks import mark_generated, restore_public_bookmarks
from services.draft_first.word_integrity import W_NS, assert_ooxml_tree_integrity, preorder_node_ids
from services.draft_first.word_inplace.preview_v2 import preview_inplace_word
from tests.test_word_preview_v2_roles import _node, _spec


def _source_with_questions(count):
    doc = Document()
    doc.add_paragraph('2026年秋季学期九月份大作业设计')
    doc.add_paragraph('五年级语文')
    doc.add_paragraph('班级：            学号：              姓名：')
    table = doc.add_table(rows=3, cols=4)
    table.cell(0, 0).text = '作业内容'
    table.cell(0, 1).text = '第一单元、第二单元第8课'
    doc.add_paragraph('一、积累与运用')
    for i in range(1, count + 1):
        p = doc.add_paragraph()
        run = p.add_run(f'{i}.旧题{i}（2分）')
        run.bold = False
        p.paragraph_format.first_line_indent = Pt(24)
        doc.add_paragraph('A．旧甲　　B．旧乙')
        doc.add_paragraph('C．旧丙　　D．旧丁')
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _xml_root(docx_bytes):
    with ZipFile(BytesIO(docx_bytes)) as pkg:
        return ET.fromstring(pkg.read('word/document.xml'))


def _bookmark_ids(root, content):
    by_mark = {node_bookmark(n['node_id']): n['node_id'] for n in content['nodes']}
    return [by_mark[m] for m in root.xpath('.//w:bookmarkStart/@w:name', namespaces=W_NS)]


class Batch2WordClaimsAndIntegrityTests(TestCase):
    def _paper(self, nodes, title='小学三年级上册语文第五、六单元测试卷'):
        return {'schema_version': 1, 'mode': 'draft_first_v1', 'revision': 1,
                'title': title, 'status': 'EDITABLE_DRAFT',
                'completeness_issues': [], 'nodes': nodes}

    def test_70plus_nested_nodes_keep_all_bookmarks_and_preorder(self):
        nodes = [_node('s1', 'section', None, 0, '积累与运用')]
        for qi in range(1, 5):
            qid = f'mc{qi}'
            nodes.append(_node(qid, 'question', 's1', qi - 1, f'选择题{qi}', str(qi)))
            nodes.extend(_node(f'{qid}_{l}', 'option', qid, oi, f'选项内容{oi}', l)
                         for oi, l in enumerate(('A', 'B', 'C', 'D')))
        nodes.extend([_node('s2', 'section', None, 1, '阅读理解'),
                      _node('m1', 'shared_material', 's2', 0, '春日散文\n春天来了。')])
        for qi in range(5, 15):
            qid = f'rq{qi}'
            nodes.append(_node(qid, 'question', 'm1', qi - 5, f'阅读大题{qi}', str(qi)))
            for si in (1, 2):
                sid = f'{qid}_sq{si}'
                nodes.append(_node(sid, 'subquestion', qid, si - 1, f'小题内容{si}', f'（{si}）'))
                nodes.append(_node(f'{sid}_as', 'answer_space', sid, 0, '____\n____'))
        self.assertGreaterEqual(len(nodes), 70)
        content = self._paper(nodes)
        root = _xml_root(preview_inplace_word(_source_with_questions(14), content, _spec())['docx'])
        self.assertEqual(_bookmark_ids(root, content), preorder_node_ids(content))
        assert_ooxml_tree_integrity(root, content)

    def test_mixed_children_keep_horizontal_options_and_exact_sibling_order(self):
        content = self._paper([
            _node('s1', 'section', None, 0, '综合实践'),
            _node('q1', 'question', 's1', 0, '混合选项题', '1'),
            _node('q1_p', 'paragraph', 'q1', 0, '题内说明文字'),
            *(_node(f'q1_{l}', 'option', 'q1', i + 1, t, l)
              for i, (l, t) in enumerate([('A', '甲'), ('B', '乙'), ('C', '丙'), ('D', '丁')])),
            _node('q1_as', 'answer_space', 'q1', 5, '____\n____'),
            _node('q2', 'question', 's1', 1, '逆序防护题', '2'),
            _node('q2_as0', 'answer_space', 'q2', 0, '作答区：\n____'),
            _node('q2_p', 'paragraph', 'q2', 1, '补充提示段落'),
            _node('q2_sq', 'subquestion', 'q2', 2, '分析原因', '（1）'),
            _node('q2_sq_as', 'answer_space', 'q2_sq', 0, '答：' + '_' * 16 + '\n' + '_' * 16),
        ])
        result = preview_inplace_word(_source_with_questions(2), content, _spec())
        doc = Document(BytesIO(result['docx']))
        self.assertEqual(len([t for t in doc.tables if t.cell(0, 0).text.strip().startswith('A.')]), 1)
        root = _xml_root(result['docx'])
        self.assertEqual(_bookmark_ids(root, content), preorder_node_ids(content))
        labelled = root.xpath('.//w:p[.//w:bookmarkStart[@w:name=$m]]', namespaces=W_NS, m=node_bookmark('q2_sq_as'))[0]
        self.assertTrue(labelled.xpath('./w:pPr/w:tabs/w:tab[@w:leader="underscore"]', namespaces=W_NS))
        assert_ooxml_tree_integrity(root, content)

    def test_single_paragraph_multi_bookmark_survives_restore_and_composite(self):
        doc = Document()
        p = doc.add_paragraph('He 1.__ went 2.__ home.')
        nids = ['sm', 'q1', 'a1', 'q2', 'a2']
        for nid in nids:
            add_bookmark(p._p, nid)
        content = self._paper([
            _node('sm', 'shared_material', None, 0, 'He 1.__ went 2.__ home.'),
            _node('q1', 'question', 'sm', 0, '', '1'),
            _node('a1', 'answer_space', 'q1', 0, '____'),
            _node('q2', 'question', 'sm', 1, '', '2'),
            _node('a2', 'answer_space', 'q2', 0, '____'),
        ])
        mark_generated(doc.element, content)
        for tag in ('bookmarkStart', 'bookmarkEnd'):
            for el in list(doc.element.iter(f'{{{W_NS["w"]}}}{tag}')):
                el.getparent().remove(el)
        buf = BytesIO()
        doc.save(buf)
        with ZipFile(BytesIO(buf.getvalue())) as pkg:
            raw_xml = pkg.read('word/document.xml')
        restored = ET.fromstring(restore_public_bookmarks({'word/document.xml': raw_xml}, content)['word/document.xml'])
        self.assertEqual(_bookmark_ids(restored, content), nids)

        cloze = self._paper([
            _node('sec1', 'section', None, 0, '一、完形填空'),
            _node('m_c', 'shared_material', 'sec1', 0, 'He 1. ______ home.'),
            _node('qc', 'question', 'm_c', 0, '', '1'),
            _node('qc_a', 'option', 'qc', 0, 'went', 'A'),
            _node('qc_b', 'option', 'qc', 1, 'go', 'B'),
            _node('sec2', 'section', None, 1, '二、语法填空'),
            _node('m_g', 'shared_material', 'sec2', 0, 'It 2. ______ well and 3. ______ fast.'),
            _node('qg1', 'question', 'm_g', 0, 'well', '2'),
            _node('qg1_as', 'answer_space', 'qg1', 0, '__'),
            _node('qg2', 'question', 'm_g', 1, 'fast', '3'),
            _node('qg2_as', 'answer_space', 'qg2', 0, '__'),
        ])
        root = _xml_root(preview_inplace_word(_source_with_questions(3), cloze, _spec())['docx'])
        self.assertEqual(set(_bookmark_ids(root, cloze)), {n['node_id'] for n in cloze['nodes']})
        assert_ooxml_tree_integrity(root, cloze)

    def test_four_dimensional_fault_injection_reports_node_labels(self):
        content = self._paper([
            _node('s1', 'section', None, 0, '阅读理解'),
            _node('q1', 'question', 's1', 0, '第一题', '8'),
            _node('p1', 'paragraph', 'q1', 0, '材料说明甲'),
            _node('p2', 'paragraph', 'q1', 1, '材料说明乙'),
            _node('sq1', 'subquestion', 'q1', 2, '第一小题', '（1）'),
            _node('sq1_as', 'answer_space', 'sq1', 0, '____\n____'),
            _node('sq2', 'subquestion', 'q1', 3, '第二小题', '（2）'),
            _node('sq2_as', 'answer_space', 'sq2', 0, '____\n____'),
        ])
        valid_root = _xml_root(preview_inplace_word(_source_with_questions(1), content, _spec())['docx'])
        find = lambda root, nid: root.xpath('.//w:bookmarkStart[@w:name=$m]', namespaces=W_NS, m=node_bookmark(nid))[0]

        missing = deepcopy(valid_root)
        target = find(missing, 'sq1_as')
        target.getparent().remove(target)
        with self.assertRaisesRegex(ValueError, r'第8题第（1）小题的作答区'):
            assert_ooxml_tree_integrity(missing, content)

        dup = deepcopy(valid_root)
        src = find(dup, 'sq2_as')
        src.addnext(deepcopy(src))
        with self.assertRaisesRegex(ValueError, r'重复书签.*第8题第（2）小题的作答区'):
            assert_ooxml_tree_integrity(dup, content)

        reordered = deepcopy(valid_root)
        w_name = f'{{{W_NS["w"]}}}name'
        b1, b2 = find(reordered, 'p1'), find(reordered, 'p2')
        b1.set(w_name, node_bookmark('p2'))
        b2.set(w_name, node_bookmark('p1'))
        with self.assertRaisesRegex(ValueError, r'阅读顺序倒序.*段落\(p2\).*段落\(p1\)'):
            assert_ooxml_tree_integrity(reordered, content)

        leaked = deepcopy(valid_root)
        a1 = find(leaked, 'sq1_as')
        a1.getparent().remove(a1)
        find(leaked, 'sq2').addnext(a1)
        with self.assertRaisesRegex(ValueError, r'归属越界.*第8题第（1）小题的作答区'):
            assert_ooxml_tree_integrity(leaked, content)

    def test_render_claims_rejects_unclaimed_and_duplicate_nodes(self):
        content = self._paper([
            _node('q1', 'question', None, 0, '第一题', '8'),
            _node('sq1', 'subquestion', 'q1', 0, '小题', '（3）'),
            _node('a1', 'answer_space', 'sq1', 0, '____'),
        ])
        claims = RenderClaims(content)
        claims.claim('q1', 'test')
        claims.claim('sq1', 'test')
        with self.assertRaisesRegex(ValueError, r'第8题第（3）小题的作答区'):
            claims.assert_complete()
        with self.assertRaisesRegex(ValueError, r'重复排版.*第8题'):
            claims.claim('q1', 'other')
