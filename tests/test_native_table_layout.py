"""Fixed row clipping is removed without touching table geometry or content."""
from copy import deepcopy
from io import BytesIO
from zipfile import ZipFile
import unittest

from docx import Document
from docx.enum.table import WD_ROW_HEIGHT_RULE
from docx.shared import Twips
from lxml import etree as ET

from services.reference_layout.native_manifest import compile_native_manifest
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_render import render_native_public
from services.reference_layout.native_table_layout import allow_table_row_growth
from tests.test_native_public_renderer import question


class NativeTableLayoutTests(unittest.TestCase):
    def fixture(self):
        document = Document()
        table = document.add_table(rows=2, cols=2)
        table.cell(0, 0).text = '旧题面'
        for row in table.rows:
            row.height = Twips(40)
            row.height_rule = WD_ROW_HEIGHT_RULE.EXACTLY
        table.cell(1, 0).merge(table.cell(1, 1))
        out = BytesIO(); document.save(out)
        return out.getvalue()

    def test_only_exact_rule_changes_minimum_grid_merge_and_text_remain(self):
        with ZipFile(BytesIO(self.fixture())) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
        before = deepcopy(root)
        report = allow_table_row_growth(root)
        self.assertEqual(len(report['changed_rows']), 2)
        self.assertEqual([r['minimum_height_twips'] for r in report['changed_rows']], ['40', '40'])
        for height in before.xpath('//w:trHeight', namespaces=NS):
            height.set(q('hRule'), 'atLeast')
        self.assertEqual(ET.tostring(root), ET.tostring(before))
        self.assertEqual(allow_table_row_growth(root)['changed_rows'], [])

    def test_public_renderer_applies_minimum_height_and_retains_all_new_text(self):
        raw = self.fixture()
        from services.reference_layout.native_manifest import source_tree
        _, paragraphs = source_tree(raw)
        bindings = [{'paragraph_id': pid, 'action': 'replace' if index == 0 else 'blank',
            'selectors': ['q1/prompt/0'] if index == 0 else []}
            for index, pid in enumerate(paragraphs)]
        manifest = compile_native_manifest(raw, {}, bindings)
        public = question(); public['prompt'][0]['text'] = '新题面需要完整显示，不能被固定表格行高裁切。' * 6
        report = {}
        data = render_native_public(raw, {}, manifest, [public], table_layout_report=report)
        document = Document(BytesIO(data))
        self.assertEqual(document.tables[0].cell(0, 0).text, public['prompt'][0]['text'])
        self.assertEqual(document.tables[0].rows[0].height.twips, 40)
        self.assertEqual(document.tables[0].rows[0].height_rule, WD_ROW_HEIGHT_RULE.AT_LEAST)
        self.assertEqual(len(report['changed_rows']), 2)

    def test_pdf_gate_still_rejects_missing_public_text(self):
        from services.reference_layout.native_pdf_gate import validate_native_pdf
        from pypdf import PdfWriter
        raw = self.fixture()
        with ZipFile(BytesIO(raw)) as archive:
            root = ET.fromstring(archive.read('word/document.xml'))
        allow_table_row_growth(root)
        out = BytesIO()
        with ZipFile(BytesIO(raw)) as archive, ZipFile(out, 'w') as result:
            for name in archive.namelist():
                result.writestr(name, ET.tostring(root) if name == 'word/document.xml' else archive.read(name))
        pdf = BytesIO(); writer = PdfWriter(); writer.add_blank_page(width=595, height=842); writer.write(pdf)
        report = validate_native_pdf(out.getvalue(), pdf.getvalue(), pdf.getvalue())
        self.assertIn('NATIVE_PUBLIC_TEXT_MISSING_IN_PDF', report['errors'])
        self.assertNotIn('NATIVE_EXACT_TABLE_ROW_UNSUPPORTED', report['errors'])
