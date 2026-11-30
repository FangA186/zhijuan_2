"""Only bounded contiguous stem/options of one source owner and public leaf are kept."""
import copy
import unittest
from lxml import etree as ET
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_structural_layout import keep_leaf_options_with_stem, preserve_source_answer_rule


def fixture(kinds):
    root = ET.Element(q('document'), nsmap={'w': NS['w']})
    body = ET.SubElement(root, q('body'))
    paragraphs, entries, components, aliases = {}, [], {}, {}
    for index, kind in enumerate(kinds):
        if kind == 'table':
            ET.SubElement(body, q('tbl'))
            continue
        role, source_owner, leaf = kind if isinstance(kind, tuple) else (kind, 'source', 'leaf')
        paragraph = ET.SubElement(body, q('p'))
        ET.SubElement(ET.SubElement(paragraph, q('r')), q('t')).text = 'source'
        pid = f'xml-p{index+1}'; paragraphs[pid] = paragraph
        selector = f'{source_owner}/' + ('option/A/' if role == 'option' else 'prompt/') + str(index)
        action = 'blank' if role == 'blank' else 'exclude' if role == 'exclude' else 'replace'
        entries.append({'paragraph_id': pid, 'action': action, 'selectors': [selector] if action == 'replace' else [], 'images': {}})
        components[selector] = {'role': role}
        aliases[selector] = f'{leaf}/' + selector.split('/', 1)[1]
    questions = [{'local_id': owner, 'children': [], 'options': [{'id': 'A'}, {'id': 'B'}]}
                 for owner in ('leaf', 'other')]
    return root, paragraphs, {'entries': entries}, questions, components, aliases


def keep_values(root):
    return [p.find('w:pPr/w:keepNext', NS).get(q('val'))
            if p.find('w:pPr/w:keepNext', NS) is not None else None for p in root.findall('w:body/w:p', NS)]


class LeafPaginationTests(unittest.TestCase):
    def test_table_blank_excluded_material_and_heading_break_the_chain(self):
        for boundary in ('table', 'blank', 'exclude', 'passage', 'question_heading'):
            args = fixture(['question_stem', boundary, 'option'])
            self.assertEqual(keep_leaf_options_with_stem(*args), 0)
            self.assertTrue(all(value is None for value in keep_values(args[0])))

    def test_different_source_owner_or_different_leaf_cannot_be_joined(self):
        for second in (('option', 'different-source', 'leaf'), ('option', 'source', 'other')):
            args = fixture(['question_stem', second])
            self.assertEqual(keep_leaf_options_with_stem(*args), 0)
            self.assertEqual(keep_values(args[0]), [None, None])

    def test_no_component_proof_or_no_aliases_is_noop(self):
        for index in (4, 5):
            args = list(fixture(['question_stem', 'option']))
            args[index] = None
            self.assertEqual(keep_leaf_options_with_stem(*args), 0)

    def test_terminal_option_breaks_existing_keepnext_and_other_geometry_is_identical(self):
        args = fixture(['question_stem', 'option', 'option', 'passage'])
        last = list(args[0].find('w:body', NS))[2]
        ET.SubElement(ET.SubElement(last, q('pPr')), q('keepNext'), {q('val'): '1'})
        before = copy.deepcopy(args[0])
        self.assertEqual(keep_leaf_options_with_stem(*args), 1)
        self.assertEqual(keep_values(args[0]), ['1', '1', '0', None])
        for tree in (before, args[0]):
            for prop in tree.xpath('//w:keepNext', namespaces=NS): prop.getparent().remove(prop)
            for prop in tree.xpath('//w:pPr', namespaces=NS):
                if len(prop) == 0: prop.getparent().remove(prop)
        self.assertEqual(ET.tostring(args[0]), ET.tostring(before))

    def test_oversized_or_option_first_or_hard_page_break_is_not_new_chain(self):
        for kinds in (['question_stem'] + ['option'] * 8, ['option', 'question_stem']):
            args = fixture(kinds)
            self.assertEqual(keep_leaf_options_with_stem(*args), 0)
        args = fixture(['question_stem', 'option'])
        first = list(args[0].find('w:body', NS))[0]
        ET.SubElement(ET.SubElement(first, q('pPr')), q('pageBreakBefore'))
        self.assertEqual(keep_leaf_options_with_stem(*args), 0)

    def test_structural_rule_rejects_hidden_nontext_symbols_and_answers(self):
        paragraph = ET.Element(q('p'))
        run = ET.SubElement(paragraph, q('r'))
        ET.SubElement(run, q('t')).text = '____'
        entry = {'action': 'blank', 'answer_space_for': 'q'}
        self.assertTrue(preserve_source_answer_rule(paragraph, entry))
        ET.SubElement(run, q('sym'), {q('char'): 'F0FC'})
        self.assertFalse(preserve_source_answer_rule(paragraph, entry))
        run.remove(run.find('w:sym', NS)); run.find('w:t', NS).text = '答案____'
        self.assertTrue(preserve_source_answer_rule(paragraph, entry))
        self.assertEqual(run.find('w:t', NS).text, '____')

    def test_mixed_rule_text_filter_keeps_original_run_properties_and_paragraph_geometry(self):
        paragraph = ET.Element(q('p'))
        properties = ET.SubElement(paragraph, q('pPr'))
        ET.SubElement(properties, q('spacing'), {q('after'): '36'})
        for text, font, underline in [('①答案A', '宋体', False), ('__  ＿', '楷体', True), ('42字', '黑体', False)]:
            run = ET.SubElement(paragraph, q('r'))
            formatting = ET.SubElement(run, q('rPr'))
            ET.SubElement(formatting, q('rFonts'), {q('eastAsia'): font})
            if underline: ET.SubElement(formatting, q('u'), {q('val'): 'single'})
            ET.SubElement(run, q('t')).text = text
        before = copy.deepcopy(paragraph)
        self.assertTrue(preserve_source_answer_rule(paragraph, {'action': 'blank', 'answer_space_for': 'q'}))
        self.assertEqual(''.join(paragraph.xpath('.//w:t/text()', namespaces=NS)), '__  ＿')
        for tree in (before, paragraph):
            for node in tree.findall('w:r/w:t', NS): node.text = ''
        self.assertEqual(ET.tostring(paragraph), ET.tostring(before))


if __name__ == '__main__': unittest.main()
