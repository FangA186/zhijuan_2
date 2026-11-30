"""Header/footer safety: complete text, fields, objects and final output must block leaks."""
from io import BytesIO
from unittest import TestCase
from docx import Document
from tests.word_inplace_fixtures import content, source_docx, spec
from tests.word_inplace_header_footer_helpers import (
    add_footer_run, add_unreferenced_footer, formula_footer, paragraph_text,
    replace_footer_bytes, saved, tamper_output_footer)
from services.draft_first.word_inplace import InplaceUnsupported, build_inplace_word
from services.draft_first.word_inplace.quality import assert_inplace_output
from services.draft_first.word_inplace.header_footer import audit_header_footer_bytes

def build(document):
    return build_inplace_word(saved(document), content(), spec())

def reasons(caught):
    return ' '.join(item['reason'] for item in caught.exception.reasons)

def assert_footer_part(result, expected):
    parts = result['plan']['header_footer']['parts']
    if expected not in parts:
        raise AssertionError('未记录审计部件：' + expected)

class BlockedContent(TestCase):
    def test_english_answer_footer_is_blocked(self):
        document = add_footer_run(Document(BytesIO(source_docx())), 'Answers: 1.A 2.B 3.C')
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        text = reasons(caught)
        self.assertIn('页脚', text)
        self.assertNotIn('Answers: 1.A 2.B 3.C', text)
        self.assertIn('word/footer1.xml', text)

    def test_answer_header_without_keyword_is_blocked(self):
        document = Document(BytesIO(source_docx()))
        document.sections[0].header.paragraphs[0].add_run('1.A 2.B 3.C')
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        self.assertIn('页眉', reasons(caught))

    def test_split_runs_mixed_language_answer_is_blocked(self):
        document = Document(BytesIO(source_docx()))
        for piece in ('Ans', 'wers:', ' 1.', 'A 2.B', ' 3.C'):
            add_footer_run(document, piece)
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        self.assertIn('页脚', reasons(caught))

    def test_legal_page_frame_with_appended_letters_is_blocked(self):
        document = formula_footer(Document(BytesIO(source_docx())))
        footer = document.sections[0].footer.paragraphs[0]
        footer.add_run('Ans')
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        self.assertIn('页脚', reasons(caught))

    def test_first_and_even_variants_are_audited(self):
        for variant in ('first', 'even'):
            document = Document(BytesIO(source_docx()))
            add_footer_run(document, 'Answers: 2.B', variant=variant)
            with self.assertRaises(InplaceUnsupported, msg=variant) as caught:
                build(document)
            self.assertIn('页脚', reasons(caught))

    def test_field_cached_answer_is_blocked(self):
        document = formula_footer(Document(BytesIO(source_docx())), page_cached='1.A 2.B')
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        self.assertIn('缓存', reasons(caught))

    def test_instruction_cached_answer_is_blocked(self):
        document = formula_footer(Document(BytesIO(source_docx())), cache_kind='instruction',
                                  page_cached='1.A')
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        self.assertIn('缓存', reasons(caught))

    def test_footer_image_is_unsupported(self):
        from PIL import Image
        image = Image.new('RGB', (20, 20), 'white')
        document = Document(BytesIO(source_docx()))
        document.sections[0].footer.paragraphs[0].add_run().add_picture(BytesIO(_png(image)))
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        self.assertIn('对象', reasons(caught))

    def test_output_tampering_is_caught_after_packing(self):
        source = saved(formula_footer(Document(BytesIO(source_docx()))))
        result = build_inplace_word(source, content(), spec())
        tampered = tamper_output_footer(result['docx'])
        with self.assertRaises(ValueError) as caught:
            assert_inplace_output(source, tampered, result['plan'], content(), spec(), None)
        self.assertIn('页脚', str(caught.exception))

    def test_unknown_content_in_unreferenced_footer_is_not_packaged(self):
        source = add_unreferenced_footer(source_docx())
        result = build_inplace_word(source, content(), spec())
        self.assertNotIn('word/footer9.xml', result['plan']['header_footer']['parts'])
        self.assertNotIn('word/footer9.xml', set(_names(result['docx'])))
        self.assertEqual(result['quality']['status'], 'REVIEW')

def _png(image):
    buffer = BytesIO()
    image.save(buffer, format='PNG')
    return buffer.getvalue()

def _names(package):
    from zipfile import ZipFile
    with ZipFile(BytesIO(package)) as archive:
        return archive.namelist()

class AllowedContent(TestCase):
    def test_real_dual_column_formula_footer_passes(self):
        document = formula_footer(Document(BytesIO(source_docx())))
        result = build(document)
        assert_footer_part(result, 'word/footer1.xml')
        self.assertEqual(result['quality']['status'], 'REVIEW')
        self.assertIn('数学试题卷', paragraph_text(_part(result, 'word/footer1.xml')))
        self.assertIn('NUMPAGES', _part(result, 'word/footer1.xml').decode())
        self.assertIn('PAGE', _part(result, 'word/footer1.xml').decode())

    def test_static_chinese_page_numbers_pass(self):
        document = Document(BytesIO(source_docx()))
        add_footer_run(document, '数学试题卷 第 1 页 共 2 页')
        result = build(document)
        self.assertEqual(result['quality']['status'], 'REVIEW')

    def test_static_english_page_numbers_pass_with_matching_title(self):
        from tests.word_inplace_header_footer_helpers import W
        payload = ('<?xml version="1.0" encoding="UTF-8"?>\n<w:ftr xmlns:w="%s">'
                   '<w:p><w:r><w:t>Math Test Page 1 of 2</w:t></w:r></w:p></w:ftr>' % W).encode()
        audit = audit_header_footer_bytes({'word/footer1.xml': payload}, ['Math Test'])
        self.assertEqual(audit['parts'], ['word/footer1.xml'])

    def test_english_footer_in_chinese_paper_is_blocked_for_title_mismatch(self):
        document = Document(BytesIO(source_docx()))
        add_footer_run(document, 'Math Test Page 1 of 2')
        with self.assertRaises(InplaceUnsupported) as caught:
            build(document)
        self.assertIn('标题', reasons(caught))
        self.assertNotIn('不受支持', reasons(caught))

    def test_english_title_with_page_fields_passes(self):
        from tests.word_inplace_header_footer_helpers import W
        payload = ('<?xml version="1.0" encoding="UTF-8"?>\n<w:ftr xmlns:w="%s">'
                   '<w:p><w:r><w:t>Math Test Page </w:t></w:r>'
                   '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                   '<w:r><w:instrText> PAGE </w:instrText></w:r>'
                   '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
                   '<w:r><w:t>1</w:t></w:r>'
                   '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
                   '<w:r><w:t> of </w:t></w:r>'
                   '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                   '<w:r><w:instrText> NUMPAGES </w:instrText></w:r>'
                   '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
                   '<w:r><w:t>2</w:t></w:r>'
                   '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>' % W).encode()
        audit = audit_header_footer_bytes({'word/footer1.xml': payload},
                                          ['Math Test'], ['数学试题卷'])
        self.assertTrue(audit['parts'])

    def test_new_question_may_use_answers_word(self):
        current = content()
        current['nodes'][1]['text'] = '新题一：Write Answers in English（　　）'
        document = formula_footer(Document(BytesIO(source_docx())))
        result = build_inplace_word(saved(document), current, spec())
        self.assertIn('Write Answers', '\n'.join(
            paragraph.text for paragraph in Document(BytesIO(result['docx'])).paragraphs))

    def test_worker_blocks_english_footer_without_saving(self):
        from hashlib import sha256
        from unittest.mock import patch
        from tests.test_layout_word_only import Drafts, Jobs, Store
        from services.draft_first.layout_worker import run_layout_job
        document = add_footer_run(Document(BytesIO(source_docx())), 'Answers: 1.A 2.B 3.C')
        source = saved(document)
        job = {'job_id': 'job', 'session_id': 'sid', 'version': 1, 'status': 'QUEUED',
               'attempts': [], 'input': {
                   'source': {'storage_key': 'source', 'sha256': sha256(source).hexdigest()},
                   'content': content(), 'spec': spec(), 'scoring': None, 'assets': {},
                   'format': 'word'}}
        jobs, store = Jobs(job), Store(source)
        with patch('services.draft_first.layout_worker.DraftRepository', Drafts), \
             patch('services.draft_first.layout_worker.TemplateFileStore', return_value=store):
            run_layout_job('job', repository=jobs, runtime=None)
        self.assertEqual(jobs.job['status'], 'FAILED')
        self.assertIn('页脚', jobs.job['error'])
        self.assertEqual(store.saved, [])

def _part(result, name):
    from zipfile import ZipFile
    with ZipFile(BytesIO(result['docx'])) as archive:
        return archive.read(name)
