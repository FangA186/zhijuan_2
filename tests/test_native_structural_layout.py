"""Production native rendering keeps safe writing rules and finite leaf option blocks."""
from io import BytesIO
from zipfile import ZipFile
import unittest
from docx import Document
from lxml import etree as ET
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import question


def package(document):
    stream = BytesIO(); document.save(stream)
    return stream.getvalue()


def document_xml(raw):
    with ZipFile(BytesIO(raw)) as archive:
        return ET.fromstring(archive.read('word/document.xml'))


class NativeStructuralLayoutTests(unittest.TestCase):
    def render_answer(self, text, *, owner='q1', underline=False):
        source = Document()
        source.add_paragraph('旧题干')
        run = source.add_paragraph().add_run(text)
        run.underline = underline
        raw = package(source)
        binding = {'paragraph_id': 'xml-p2', 'action': 'blank', 'selectors': [None]}
        if owner: binding['answer_space_for'] = owner
        manifest = compile_native_manifest(raw, {'version': 1}, [
            {'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['q1/prompt/0']}, binding])
        result = render_native_public(raw, {'version': 1}, manifest, [question()])
        return document_xml(result).findall('w:body/w:p', NS)[1]

    def test_real_render_preserves_only_authorized_pure_source_underscore_rules(self):
        for text in ('___________', '  ___  ＿  ', '     '):
            with self.subTest(text=text):
                paragraph = self.render_answer(text, underline=True)
                self.assertEqual(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS)), text)
                self.assertIsNotNone(paragraph.find('w:r/w:rPr/w:u', NS))

    def test_source_answer_text_or_unauthorized_rules_are_still_cleared(self):
        for text, owner in (('答案', 'q1'), ('____', None), ('①答案123', 'q1')):
            with self.subTest(text=text, owner=owner):
                paragraph = self.render_answer(text, owner=owner, underline=True)
                self.assertEqual(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS)), '')

    def test_mixed_source_labels_are_removed_but_existing_underscores_are_preserved(self):
        paragraph = self.render_answer('①题：' + '_' * 74, underline=True)
        self.assertEqual(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS)), '_' * 74)
        self.assertIsNotNone(paragraph.find('w:r/w:rPr/w:u', NS))
        paragraph = self.render_answer('答案 A1：  __字母＿ ②____', underline=True)
        self.assertEqual(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS)), '   __＿ ____')
        paragraph = self.render_answer('①答案文字  ②123', underline=True)
        self.assertEqual(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS)), '')

    def test_real_render_keeps_contiguous_same_leaf_stem_and_options_together(self):
        document = Document()
        for text in ('旧题干', 'A.旧选项', 'B.旧选项'):
            document.add_paragraph(text)
        raw = package(document)
        selectors = ['source/prompt/0', 'source/option/A/0', 'source/option/B/0']
        bindings = [{'paragraph_id': f'xml-p{i+1}', 'action': 'replace', 'selectors': [selector]}
                    for i, selector in enumerate(selectors)]
        manifest = compile_native_manifest(raw, {'version': 1}, bindings)
        value = question(); value.update(kind='single_choice', options=[
            {'id': 'A', 'content': [{'type': 'text', 'text': '公开甲'}]},
            {'id': 'B', 'content': [{'type': 'text', 'text': '公开乙'}]}])
        components = {selector: {'role': 'question_stem' if i == 0 else 'option'}
                      for i, selector in enumerate(selectors)}
        aliases = {selector: 'q1/' + selector.split('/', 1)[1] for selector in selectors}
        result = render_native_public(raw, {'version': 1}, manifest, [value],
            question_aliases={'source': 'q1'}, selector_aliases=aliases, semantic_components=components)
        paragraphs = document_xml(result).findall('w:body/w:p', NS)
        self.assertEqual([p.find('w:pPr/w:keepNext', NS).get(q('val'))
                          if p.find('w:pPr/w:keepNext', NS) is not None else None for p in paragraphs], ['1', '1', '0'])
        self.assertIn('公开甲', ''.join(document_xml(result).xpath('//w:t/text()', namespaces=NS)))


if __name__ == '__main__': unittest.main()
