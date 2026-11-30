"""Retain an existing separate subject heading without inventing a new title."""
from io import BytesIO
import unittest
from docx import Document
from tests.word_inplace_fixtures import source_docx, content, spec
from services.draft_first.word_inplace import build_inplace_word, InplaceUnsupported

class SeparateTitleTests(unittest.TestCase):
    def test_unchanged_first_line_and_subject_line(self):
        paper=content();paper['title']='旧卷标题'
        result=build_inplace_word(source_docx(),paper,spec(),None,{},None)
        paragraphs=Document(BytesIO(result['docx'])).paragraphs
        self.assertEqual(paragraphs[0].text,'旧卷标题')
        self.assertEqual(paragraphs[1].text,'数学试题卷')
        self.assertEqual(result['quality']['issues'],[])

    def test_changed_title_without_source_suffix_still_needs_known_mapping(self):
        paper=content();paper['title']='另一个标题'
        with self.assertRaises(InplaceUnsupported):
            build_inplace_word(source_docx(),paper,spec(),None,{},None)

    def test_unclassified_short_header_is_not_preserved(self):
        document=Document(BytesIO(source_docx()));document.paragraphs[1].text='答案：A'
        buffer=BytesIO();document.save(buffer)
        paper=content();paper['title']='旧卷标题'
        with self.assertRaises(InplaceUnsupported):
            build_inplace_word(buffer.getvalue(),paper,spec(),None,{},None)
