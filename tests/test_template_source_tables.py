"""Physical cell geometry becomes editable only after AI assigns one semantic container."""
import unittest

from services.template_documents.source_tables import coalesce_tables
from tests import test_template_source_docx as fixtures


class SourceTableTests(unittest.TestCase):
    def source(self, merged=False):
        cell = lambda text: '<w:tc><w:p><w:r><w:t>' + text + '</w:t></w:r></w:p></w:tc>'
        body = '<w:tbl><w:tr>' + cell('月份') + cell('产量') + '</w:tr><w:tr>' + cell('一月') + cell('12') + '</w:tr></w:tbl>'
        if merged:
            body = body.replace('<w:tc>', '<w:tc><w:tcPr><w:gridSpan w:val="2"/></w:tcPr>', 1)
        return fixtures.DocxSourceTests().parse(fixtures.make_docx(body))

    def payload(self, sources):
        blocks = [{'id': source['source_id'], 'type': 'text', 'text': source['text'],
                   'source_ids': [source['source_id']], 'source_anchor': {'asset_id': 'a', 'page': None}}
                  for source in sources]
        return {'document': {'document': {'blocks': blocks}, 'sections': []}, 'answers': []}

    def test_rectangular_source_table_hydrates_exact_cell_text(self):
        sources = self.source()
        self.assertEqual([row['text'] for row in sources], ['月份', '产量', '一月', '12'])
        original = self.payload(sources)
        result = coalesce_tables(original, sources)
        table = result['document']['document']['blocks'][0]
        self.assertEqual(table['type'], 'table')
        self.assertEqual(table['rows'], [['月份', '产量'], ['一月', '12']])
        self.assertEqual(table['source_ids'], [source['source_id'] for source in sources])
        self.assertEqual(len(original['document']['document']['blocks']), 4)

    def test_layout_table_split_across_semantic_nodes_is_not_recombined(self):
        sources = self.source()
        payload = self.payload(sources)
        payload['answers'] = [{'blocks': payload['document']['document']['blocks'][2:]}]
        payload['document']['document']['blocks'] = payload['document']['document']['blocks'][:2]
        self.assertEqual(coalesce_tables(payload, sources), payload)

    def test_merged_table_geometry_does_not_guess_rectangular_cells(self):
        self.assertTrue(all('table_cell' not in source for source in self.source(merged=True)))


if __name__ == '__main__':
    unittest.main()
