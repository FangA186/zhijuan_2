"""Actual renderer must keep leaf diagrams with stems and repeat proven table headers."""
from io import BytesIO
from zipfile import ZipFile
import unittest
from docx import Document
from lxml import etree as ET
from PIL import Image
from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_render import render_native_public
from tests.test_native_public_renderer import question


def save(document):
    output = BytesIO(); document.save(output)
    return output.getvalue()


def xml(raw):
    with ZipFile(BytesIO(raw)) as package:
        return ET.fromstring(package.read('word/document.xml'))


class NativePaginationRenderTests(unittest.TestCase):
    def test_same_leaf_stem_diagram_pair_kept_without_changing_image_geometry(self):
        image = BytesIO(); Image.new('RGB', (4, 4), 'white').save(image, format='PNG')
        picture = image.getvalue()
        document = Document(); document.add_paragraph('原题干')
        document.add_paragraph().add_run().add_picture(BytesIO(picture))
        raw = save(document)
        rid = xml(raw).xpath('//*[local-name()="blip"]/@*[local-name()="embed"]')[0]
        bindings = [{'paragraph_id': 'xml-p1', 'action': 'replace', 'selectors': ['source/prompt/0']},
                    {'paragraph_id': 'xml-p2', 'action': 'replace', 'selectors': [None, None],
                     'images': {rid: 'source/prompt/1'}}]
        manifest = compile_native_manifest(raw, {}, bindings)
        value = question(); value['prompt'].append({'type': 'asset', 'asset_id': 'asset', 'alt': '公开题图'})
        components = {'source/prompt/0': {'role': 'question_stem', 'source_order': 1},
                      'source/prompt/1': {'role': 'diagram', 'source_order': 2}}
        aliases = {'source/prompt/0': 'q1/prompt/0', 'source/prompt/1': 'q1/prompt/1'}
        report = {}
        result = render_native_public(raw, {}, manifest, [value], asset_resolver=lambda *_: picture,
            question_aliases={'source': 'q1'}, selector_aliases=aliases, semantic_components=components,
            table_layout_report=report)
        paragraphs = xml(result).findall('w:body/w:p', NS)
        self.assertEqual([p.find('w:pPr/w:keepNext', NS).get(q('val'))
                          if p.find('w:pPr/w:keepNext', NS) is not None else None for p in paragraphs], ['1', '0'])
        self.assertEqual(xml(raw).xpath('//*[local-name()="extent"]/@*'), xml(result).xpath('//*[local-name()="extent"]/@*'))
        self.assertEqual(report['pagination']['diagram_pairs'], [['xml-p1', 'xml-p2']])

    def test_header_only_rows_repeat_and_bind_first_data_row_not_entire_table(self):
        document = Document(); table = document.add_table(rows=5, cols=2)
        for cell in table._cells: cell.text = '原单元格'
        raw = save(document)
        selectors = [f'source/prompt/0/header/{i}' for i in range(2)] + [
            f'source/prompt/0/cell/{row}/{col}' for row in range(4) for col in range(2)]
        bindings = [{'paragraph_id': f'xml-p{i+1}', 'action': 'replace', 'selectors': [s]}
                    for i, s in enumerate(selectors)]
        components = {s: {'role': 'table_header' if i < 2 else 'table_cell', 'source_order': i+1,
                          'table_coordinates': {'table': 0, 'row': i//2}}
                      for i, s in enumerate(selectors)}
        value = question(); value['prompt'] = [{'type': 'table', 'headers': ['标题甲', '标题乙'],
            'rows': [['数据甲', '数据乙'], ['数据丙', '数据丁'], ['数据戊', '数据己'], ['数据庚', '数据辛']]}]
        manifest = compile_native_manifest(raw, {}, bindings)
        report = {}
        result = render_native_public(raw, {}, manifest, [value], question_aliases={'source': 'q1'},
            selector_aliases={s: 'q1/' + s.split('/', 1)[1] for s in selectors},
            semantic_components=components, table_layout_report=report)
        rows = xml(result).findall('w:body/w:tbl/w:tr', NS)
        self.assertIsNotNone(rows[0].find('w:trPr/w:tblHeader', NS))
        self.assertIsNone(rows[1].find('w:trPr/w:tblHeader', NS))
        self.assertEqual(rows[1].findall('.//w:p', NS)[-1].find('w:pPr/w:keepNext', NS).get(q('val')), '0')
        self.assertTrue(all(p.find('w:pPr/w:keepNext', NS) is None for p in rows[2].findall('.//w:p', NS)))
        self.assertEqual(report['pagination']['tables'][0]['header_rows'], [0])

    def test_small_table_trusted_blank_cells_drop_old_words_and_keep_prefix_with_entire_leaf(self):
        document = Document()
        for text in ('源标题', '源要求', '源补充'):
            document.add_paragraph(text)
        table = document.add_table(rows=4, cols=2)
        source_cells = ['源表头甲', '源表头乙', '源行名甲', ' ' * 37 + '①PRIVATEANSWERSENTINEL',
                        '源行名乙', ' ' * 37 + '②旧答案', '源行名丙', '源数据']
        for cell, text in zip(table._cells, source_cells, strict=True):
            cell.text = text
        raw = save(document)
        blank_positions = {7, 9}
        components, aliases, bindings = {}, {}, []
        prompt_index = 0
        for index in range(1, 12):
            if index in blank_positions:
                bindings.append({'paragraph_id': f'xml-p{index}', 'action': 'blank',
                                 'selectors': [None], 'answer_space_for': 'source'})
                continue
            selector = f'source/prompt/{prompt_index}'
            roles = {1: 'question_heading', 2: 'question_stem', 3: 'question_heading',
                     4: 'table_header', 5: 'table_header', 6: 'row_label',
                     8: 'row_label', 10: 'row_label', 11: 'table_cell'}
            components[selector] = {'role': roles[index], 'source_order': index,
                'table_coordinates': {'table': 0, 'row': (index - 4) // 2} if index >= 4 else None}
            aliases[selector] = f'q1/prompt/{prompt_index}'
            bindings.append({'paragraph_id': f'xml-p{index}', 'action': 'replace', 'selectors': [selector]})
            prompt_index += 1
        value = question(); value['prompt'] = [{'type': 'text', 'text': f'公开片段{i}'} for i in range(9)]
        manifest = compile_native_manifest(raw, {}, bindings)
        report = {}
        result = render_native_public(raw, {}, manifest, [value], question_aliases={'source': 'q1'},
            selector_aliases=aliases, semantic_components=components, table_layout_report=report)
        root = xml(result)
        visible = ''.join(root.xpath('//w:t/text()', namespaces=NS))
        self.assertNotIn('PRIVATEANSWERSENTINEL', visible)
        self.assertNotIn('旧答案', visible)
        self.assertNotIn('①', visible)
        self.assertNotIn('②', visible)
        blank_cells = [root.findall('w:body/w:tbl/w:tr', NS)[row].findall('w:tc', NS)[1] for row in (1, 2)]
        self.assertTrue(all(''.join(cell.xpath('.//w:t/text()', namespaces=NS)) == '' for cell in blank_cells))
        evidence = report['pagination']['tables'][0]
        self.assertTrue(evidence['small_leaf_table'])
        self.assertEqual(evidence['prefix_paragraphs'], ['xml-p1', 'xml-p2', 'xml-p3'])
        table_paragraphs = root.findall('w:body/w:tbl//w:p', NS)
        self.assertEqual([p.find('w:pPr/w:keepNext', NS).get(q('val')) for p in table_paragraphs], ['1'] * 7 + ['0'])


if __name__ == '__main__': unittest.main()
