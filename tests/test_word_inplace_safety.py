"""R1 safety: unknown or answer-like frame content must never reach a downloadable student Word."""
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch
from docx import Document
from docx.oxml.ns import qn
from tests.word_inplace_fixtures import content, source_docx, spec
from tests.test_layout_word_only import Drafts, Jobs, Store
from services.draft_first.word_inplace import InplaceUnsupported, build_inplace_word


def saved(document):
    buffer = BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def insert_before_first_question(document, text, *, index=5):
    document.paragraphs[index].insert_paragraph_before(text)
    return document


def output_text(result):
    return '\n'.join(paragraph.text for paragraph in Document(BytesIO(result['docx'])).paragraphs)


class AnswerLeak(TestCase):
    def test_answer_block_in_section_preamble_is_removed_by_trusted_rule(self):
        document = insert_before_first_question(
            Document(BytesIO(source_docx())), '参考答案：第一题A，第二题B。此为旧卷私有答案。')
        result = build_inplace_word(saved(document), content(), spec())
        text = output_text(result)
        self.assertNotIn('此为旧卷私有答案', text)
        self.assertNotIn('参考答案：第一题A', text)
        plan = result['plan']
        removed = [row for row in plan['coverage'] if row['action'] == 'remove']
        self.assertTrue(removed, '答案块必须按受信规则记录剔除')
        self.assertEqual(result['quality']['status'], 'REVIEW')
        self.assertFalse(any('旧卷私有答案' in warning for warning in result['quality']['warnings']))

    def test_short_answer_table_without_keyword_is_blocked_not_preserved(self):
        document = insert_before_first_question(Document(BytesIO(source_docx())), '速查：1.A 2.B 3.C')
        with self.assertRaises(InplaceUnsupported) as caught:
            build_inplace_word(saved(document), content(), spec())
        reasons = ' '.join(item['reason'] for item in caught.exception.reasons)
        self.assertIn('无法确定归属', reasons)

    def test_unknown_header_note_is_blocked_with_location(self):
        document = Document(BytesIO(source_docx()))
        document.paragraphs[0].insert_paragraph_before('仅供教师参考：旧卷答案见附件。')
        with self.assertRaises(InplaceUnsupported) as caught:
            build_inplace_word(saved(document), content(), spec())
        self.assertTrue(any(item['block_id'].startswith('b') for item in caught.exception.reasons))

    def test_public_student_info_label_is_preserved(self):
        document = insert_before_first_question(Document(BytesIO(source_docx())),
                                                '姓名：________　班级：________')
        result = build_inplace_word(saved(document), content(), spec())
        text = output_text(result)
        self.assertIn('姓名：________', text)
        row = next(item for item in result['plan']['coverage']
                   if item['action'] == 'preserve' and item.get('form') == 'label')
        self.assertTrue(row)

    def test_public_exam_instruction_is_preserved(self):
        document = insert_before_first_question(Document(BytesIO(source_docx())),
                                                '请将答案填涂在答题卡上。')
        result = build_inplace_word(saved(document), content(), spec())
        self.assertIn('请将答案填涂在答题卡上', output_text(result))
        row = next(item for item in result['plan']['coverage']
                   if item['action'] == 'preserve' and item.get('form') == 'instruction')
        self.assertTrue(row)

    def test_instruction_with_embedded_answers_is_blocked(self):
        document = insert_before_first_question(
            Document(BytesIO(source_docx())), '请将答案1.A 2.B 3.C填涂在答题卡上')
        with self.assertRaises(InplaceUnsupported) as caught:
            build_inplace_word(saved(document), content(), spec())
        text = ' '.join(item['reason'] for item in caught.exception.reasons)
        self.assertIn('无法确定归属', text)
        self.assertNotIn('1.A 2.B 3.C', text)

    def test_instruction_cannot_smuggle_extra_words(self):
        document = insert_before_first_question(
            Document(BytesIO(source_docx())), '请将答案见附件填涂在答题卡上')
        with self.assertRaises(InplaceUnsupported) as caught:
            build_inplace_word(saved(document), content(), spec())
        self.assertIn('无法确定归属', ' '.join(item['reason'] for item in caught.exception.reasons))

    def test_exact_safe_instruction_variants_pass(self):
        document = insert_before_first_question(
            Document(BytesIO(source_docx())), '请把答案写在答题纸上。')
        result = build_inplace_word(saved(document), content(), spec())
        self.assertIn('请把答案写在答题纸上', output_text(result))

    def test_new_question_may_use_common_answer_words(self):
        current = content()
        current['nodes'][1]['text'] = '新题一：请写出本题参考答案，并说明理由（　　）'
        document = insert_before_first_question(
            Document(BytesIO(source_docx())), '参考答案：第一题A，第二题B。此为旧卷私有答案。')
        result = build_inplace_word(saved(document), current, spec())
        text = output_text(result)
        self.assertIn('请写出本题参考答案', text)
        self.assertNotIn('此为旧卷私有答案', text)

    def test_hidden_text_in_preserved_frame_is_blocked(self):
        document = insert_before_first_question(Document(BytesIO(source_docx())), '姓名：________')
        paragraph = document.paragraphs[5]
        run = paragraph.runs[0]
        run._r.get_or_add_rPr().append(_vanish())
        with self.assertRaises(InplaceUnsupported) as caught:
            build_inplace_word(saved(document), content(), spec())
        self.assertIn('隐藏', ' '.join(item['reason'] for item in caught.exception.reasons))

    def test_footer_answer_leak_is_blocked(self):
        document = Document(BytesIO(source_docx()))
        footer = document.sections[0].footer.paragraphs[0]
        footer.add_run('参考答案：A')
        with self.assertRaises(InplaceUnsupported) as caught:
            build_inplace_word(saved(document), content(), spec())
        reasons = ' '.join(item['reason'] for item in caught.exception.reasons)
        self.assertIn('页脚', reasons)

    def test_comments_and_tracked_changes_are_blocked(self):
        source = _with_part(source_docx(), 'word/comments.xml', _comments_xml())
        with self.assertRaises(InplaceUnsupported) as caught:
            build_inplace_word(source, content(), spec())
        self.assertIn('批注', ' '.join(item['reason'] for item in caught.exception.reasons))

    def test_worker_saves_no_student_preview_when_safety_blocks(self):
        document = insert_before_first_question(Document(BytesIO(source_docx())), '速查：1.A 2.B 3.C')
        source = saved(document)
        job = {'job_id': 'job', 'session_id': 'sid', 'version': 1, 'status': 'QUEUED',
               'attempts': [], 'input': {
                   'source': {'storage_key': 'source', 'sha256': sha256(source).hexdigest()},
                   'content': content(), 'spec': spec(), 'scoring': None, 'assets': {},
                   'format': 'word'}}
        jobs, store = Jobs(job), Store(source)
        from services.draft_first.layout_worker import run_layout_job
        with patch('services.draft_first.layout_worker.DraftRepository', Drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store):
            run_layout_job('job', repository=jobs, runtime=None)
        self.assertEqual(jobs.job['status'], 'FAILED')
        self.assertEqual(store.saved, [])
        self.assertIn('不支持原位替换', jobs.job['error'])


def _vanish():
    from docx.oxml import OxmlElement
    element = OxmlElement('w:vanish')
    return element


def _with_part(source, name, data):
    from zipfile import ZipFile, ZIP_DEFLATED
    from io import BytesIO as Buffer
    target = Buffer()
    with ZipFile(Buffer(source)) as old, ZipFile(target, 'w', ZIP_DEFLATED) as new:
        for item in old.infolist():
            new.writestr(item, old.read(item.filename))
        new.writestr(name, data)
    return target.getvalue()


def _comments_xml():
    return ('<?xml version="1.0" encoding="UTF-8"?>'
            '<w:comments xmlns:w="http://schemas.openxmlformats.org/'
            'wordprocessingml/2006/main"><w:comment w:id="1" w:author="t" w:date="2026-11-14T00:00:00Z">'
            '<w:p><w:r><w:t>旧答案</w:t></w:r></w:p></w:comment></w:comments>')
