"""Contract, render and quality checks for the in-place Word replacement strategy."""
import json
from copy import deepcopy
from io import BytesIO
from unittest import TestCase
from zipfile import ZipFile
from docx import Document
from lxml import etree as ET
from services.draft_first.word_inplace import (InplaceUnsupported, build_inplace_word,
                                               compile_inplace_plan)
from services.draft_first.word_inplace.compile import validate_plan
from services.draft_first.word_inplace.inventory import read_source
from services.draft_first.word_inplace.render import render_inplace_docx
from .word_inplace_fixtures import content, source_docx, spec


class PlanCase(TestCase):
    def setUp(self):
        self.source = source_docx()
        self.content = content()
        self.spec = spec()

    def test_plan_covers_source_and_updates_header_metadata(self):
        plan = compile_inplace_plan(self.source, self.content, self.spec)
        self.assertEqual(plan['counts'], {'sections': 2, 'questions': 3})
        fields = {field['field']: field for field in plan['metadata']['fields']}
        self.assertEqual(fields['title']['value'], '2026年春学期九年级质检')
        self.assertEqual(fields['title_suffix']['value'], '数学试题卷')
        self.assertEqual(fields['author']['value'], '命题人：________')
        self.assertFalse(fields['author']['adopted'])
        self.assertIn('共3个小题', fields['summary']['value'])
        self.assertIn('满分待评分', fields['summary']['value'])
        self.assertIn('共页数待核对', fields['summary']['value'])
        self.assertIn('考试用时90分钟', fields['summary']['value'])
        self.assertEqual([len(item['questions']) for item in plan['sections']], [2, 1])
        self.assertEqual({item['action'] for item in plan['coverage']},
                         {'metadata', 'heading', 'replace'})
        index = read_source(self.source)
        self.assertEqual(len(plan['coverage']), len(index['blocks']))

    def test_question_count_mismatch_is_explicitly_unsupported(self):
        broken = deepcopy(self.content)
        broken['nodes'].append({'node_id': 'q_extra', 'kind': 'question',
                                'parent_id': 'sec_s1', 'order': 3, 'number_label': '3',
                                'text': '多余新题'})
        with self.assertRaisesRegex(InplaceUnsupported, '不一致|题号|数量'):
            compile_inplace_plan(self.source, broken, self.spec)

    def test_schema_and_cross_checks_reject_incomplete_plan(self):
        plan = compile_inplace_plan(self.source, self.content, self.spec)
        validate_plan(plan, read_source(self.source), self.content)
        missing = {key: value for key, value in plan.items() if key != 'counts'}
        with self.assertRaises(Exception):
            validate_plan(missing, read_source(self.source), self.content)


class RenderCase(TestCase):
    def setUp(self):
        self.source = source_docx()
        self.content = content()
        self.spec = spec()
        self.plan = compile_inplace_plan(self.source, self.content, self.spec)
        self.built = build_inplace_word(self.source, self.content, self.spec, None, {}, None,
                                        proposal=None)

    def text(self, data=None):
        document = Document(BytesIO(data or self.built['docx']))
        return '\n'.join(paragraph.text for paragraph in document.paragraphs)

    def test_new_questions_replace_old_and_frame_survives(self):
        text = self.text()
        self.assertIn('2026年春学期九年级质检', text)
        self.assertIn('数学试题卷', text)
        self.assertIn('命题人：________', text)
        self.assertIn('共页数待核对', text)
        self.assertIn('新题一', text)
        self.assertIn('新题三', text)
        paragraphs = Document(BytesIO(self.built['docx'])).paragraphs
        self.assertGreaterEqual(len([item for item in paragraphs if not item.text]), 4)
        for token in ('旧题一', '旧题二', '旧题三', '命题人：张三', '满分100分'):
            self.assertNotIn(token, text)
        with ZipFile(BytesIO(self.built['docx'])) as package:
            root = ET.fromstring(package.read('word/document.xml'))
            names = package.namelist()
        marks = root.xpath('//w:bookmarkStart/@w:name',
                           namespaces={'w': 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'})
        self.assertEqual(len(marks), len(self.content['nodes']))
        self.assertEqual(len(set(marks)), len(marks))
        self.assertNotIn('word/embeddings', ' '.join(names))
        self.assertFalse(any(name.startswith('word/media/') for name in names))

    def test_quality_is_review_with_word_only_provenance(self):
        quality = self.built['quality']
        self.assertEqual(quality['status'], 'REVIEW')
        self.assertTrue(quality['word_only'])
        self.assertEqual(quality['question_count'], 3)
        self.assertTrue(any('WPS' in warning or '页' in warning for warning in quality['warnings']))
        self.assertEqual(self.built['artifact']['strategy'], 'word_inplace_v1')

    def test_changed_source_anchors_abort_before_writing(self):
        changed = inserted_paragraph_bytes(self.source)
        plan = self.plan
        with self.assertRaisesRegex(ValueError, '指纹|已改变|计划过期'):
            render_inplace_docx(changed, plan, self.content, self.spec)


def inserted_paragraph_bytes(source):
    """Structure change: a new body paragraph shifts every positional anchor."""
    document = Document(BytesIO(source))
    element = document.paragraphs[0]._p
    element.addprevious(deepcopy(element))
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


class NumberingCase(TestCase):
    def test_auto_number_start_and_chinese_heading(self):
        from services.draft_first.word_inplace.numbering import (display_number,
                                                                paragraph_numbering,
                                                                read_definitions)
        definitions = read_definitions('''<w:numbering xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:abstractNum w:abstractNumId="0"><w:lvl w:ilvl="0"><w:start w:val="19"/>
            <w:numFmt w:val="decimal"/><w:lvlText w:val="%1."/></w:lvl></w:abstractNum>
            <w:abstractNum w:abstractNumId="1"><w:lvl w:ilvl="0"><w:start w:val="2"/>
            <w:numFmt w:val="chineseCounting"/><w:lvlText w:val="%1、"/></w:lvl></w:abstractNum>
            <w:num w:numId="2"><w:abstractNumId w:val="0"/></w:num>
            <w:num w:numId="1"><w:abstractNumId w:val="1"/></w:num>
        </w:numbering>''')
        question = ET.fromstring(b'''<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:pPr><w:numPr><w:numId w:val="2"/></w:numPr></w:pPr></w:p>''')
        heading = ET.fromstring(b'''<w:p xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
            <w:pPr><w:numPr><w:numId w:val="1"/></w:numPr></w:pPr></w:p>''')
        counters = {}
        self.assertEqual(display_number(paragraph_numbering(question, definitions, counters)), '19')
        self.assertEqual(display_number(paragraph_numbering(heading, definitions, counters)), '二')
