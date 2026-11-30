"""Offline real-converter proof and strict linebox support boundaries."""
from copy import deepcopy
from io import BytesIO
import hashlib
import unittest
from unittest.mock import Mock
from docx import Document
from docx.shared import Pt, RGBColor
from docx.enum.text import WD_LINE_SPACING, WD_ALIGN_PARAGRAPH
from lxml import etree as ET

import services.api.settings  # Existing local converter/font configuration; no network call.
from services.reference_layout.native_manifest import digest
from services.reference_layout.native_model import NS, q
from services.reference_layout.native_lineboxes import preserve_source_lineboxes
from services.reference_layout.native_linebox_probe import package, make_probe, simple_body_paragraph
from services.reference_layout.native_linebox_flow import flow_signature, document_columns
from services.reference_layout.native_linebox_pdf import measured_lineboxes, unchanged_probe
from services.template_documents.source_conversion import docx_to_pdf


def document(long=False, mixed=False):
    doc = Document()
    doc.styles['Normal'].paragraph_format.space_before = Pt(0)
    doc.styles['Normal'].paragraph_format.space_after = Pt(0)
    for text in [('alpha beta gamma delta ' * 35 if long else 'A short prompt.'), 'Next anchor marker.']:
        paragraph = doc.add_paragraph()
        paragraph.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        paragraph.paragraph_format.line_spacing_rule = WD_LINE_SPACING.EXACTLY
        paragraph.paragraph_format.line_spacing = Pt(18)
        tokens = [text[:len(text)//2], text[len(text)//2:]] if mixed else [text]
        for index, token in enumerate(tokens):
            run = paragraph.add_run(token); run.font.name = 'Arial' if mixed and index else 'Times New Roman'; run.font.size = Pt(12)
            run.font.color.rgb = RGBColor(0, 0, 0); run.font.underline = False
    output = BytesIO(); doc.save(output)
    return output.getvalue()


def manifest(source):
    value = {'schema_version': 1, 'source_sha256': hashlib.sha256(source).hexdigest(),
             'student_section_id': None, 'entries': [
                 {'paragraph_id': f'xml-p{index}', 'action': 'replace', 'selectors': [f'q{index}/prompt/0'],
                  'images': {}} for index in (1, 2)]}
    return {**value, 'manifest_digest': digest(value)}


class NativeLineboxTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source, cls.candidate = document(True, mixed=True), document(False)
        cls.manifest = manifest(cls.source)
        cls.adjusted, cls.report = preserve_source_lineboxes(cls.source, cls.candidate, cls.manifest,
            structure_version=4, profile_digest='a' * 64)

    def test_real_converter_probe_has_zero_ink_change_and_next_anchor_advances_exact_delta(self):
        self.assertEqual(self.report['status'], 'APPLIED')
        self.assertEqual(len(self.report['changed_paragraphs']), 1)
        change = self.report['changed_paragraphs'][0]
        self.assertEqual(change['paragraph_id'], 'xml-p1')
        self.assertGreater(change['added_after_twips'], 0)
        ids, columns = ['xml-p1', 'xml-p2'], [(0, 1000)]
        original_pdf = docx_to_pdf(self.candidate)
        marker, allowed = make_probe(self.candidate, ids)
        before_pdf = docx_to_pdf(marker)
        unchanged_probe(original_pdf, before_pdf)
        after_probe, after_allowed = make_probe(self.adjusted, ids)
        after_pdf = docx_to_pdf(after_probe)
        unchanged_probe(docx_to_pdf(self.adjusted), after_pdf)
        exact = {pid: 18 for pid in ids}
        before = measured_lineboxes(before_pdf, allowed, columns, exact)['xml-p2']
        after = measured_lineboxes(after_pdf, after_allowed, columns, exact)['xml-p2']
        self.assertEqual((before['page'], before['column']), (after['page'], after['column']))
        delta = before['rectangles'][0][1] - after['rectangles'][0][1]
        self.assertAlmostEqual(delta, change['added_after_twips'] / 20, delta=0.1)
        _, left = package(self.candidate); _, right = package(self.adjusted)
        self.assertEqual(left.xpath('//w:t/text()', namespaces=NS), right.xpath('//w:t/text()', namespaces=NS))
        self.assertEqual(self.report['source_sha256'], self.manifest['source_sha256'])
        self.assertEqual(self.report['structure_version'], 4)
        self.assertEqual(self.report['semantic_profile_digest'], 'a' * 64)

    def test_stale_source_manifest_or_binding_refuses_before_conversion(self):
        for change in ({'source_sha256': '0' * 64}, {'manifest_digest': '0' * 64}):
            converter = Mock()
            with self.assertRaisesRegex(ValueError, 'FROZEN_BINDING_INVALID'):
                preserve_source_lineboxes(self.source, self.candidate, {**self.manifest, **change},
                    structure_version=4, profile_digest='a' * 64, converter=converter)
            converter.assert_not_called()
        converter = Mock()
        with self.assertRaisesRegex(ValueError, 'FROZEN_BINDING_INVALID'):
            preserve_source_lineboxes(self.source, self.candidate, self.manifest,
                structure_version=4, profile_digest='stale', converter=converter)
        converter.assert_not_called()

    def test_complex_content_and_duplicate_ids_are_not_measured(self):
        _, root = package(self.candidate); node = root.findall('.//w:p', NS)[0]
        self.assertTrue(simple_body_paragraph(node))
        for tag in ('hyperlink', 'fldSimple', 'drawing'):
            trial = deepcopy(node); trial.append(ET.Element(q(tag)))
            body = ET.Element(q('body')); body.append(trial)
            self.assertFalse(simple_body_paragraph(trial))
        with self.assertRaisesRegex(ValueError, 'DUPLICATE_SOURCE_ID'):
            make_probe(self.candidate, ['xml-p1', 'xml-p1'])
        with self.assertRaisesRegex(ValueError, 'PARAGRAPH_COUNT_CHANGED'):
            make_probe(self.candidate, ['xml-p1'])

    def test_hidden_style_spacing_auto_and_contextual_defaults_are_resolved(self):
        files, root = package(self.candidate); paragraph = root.findall('.//w:p', NS)[0]
        self.assertIsNotNone(flow_signature(files, paragraph))
        styles = ET.fromstring(files['word/styles.xml'])
        default = next(node for node in styles.findall('w:style', NS)
                       if node.get(q('type')) == 'paragraph' and node.get(q('default')) == '1')
        props = default.find('w:pPr', NS)
        for key, value in [('after', '120'), ('beforeAutospacing', '1')]:
            changed = deepcopy(files); tree = deepcopy(styles)
            p = tree.find("w:style[@w:styleId='Normal']/w:pPr", NS)
            spacing = p.find('w:spacing', NS)
            if spacing is None: spacing = ET.SubElement(p, q('spacing'))
            spacing.set(q(key), value)
            changed['word/styles.xml'] = ET.tostring(tree)
            self.assertIsNone(flow_signature(changed, paragraph))
        ET.SubElement(props, q('contextualSpacing'))
        altered = {**files, 'word/styles.xml': ET.tostring(styles)}
        self.assertIsNone(flow_signature(altered, paragraph))

    def test_combining_marks_and_oversized_or_positioned_runs_are_conservatively_unsupported(self):
        for kind in ('combining', 'oversized', 'position'):
            files, root = package(self.candidate); paragraph = root.findall('.//w:p', NS)[0]
            run = paragraph.find('w:r', NS); props = run.find('w:rPr', NS)
            if kind == 'combining': run.find('w:t', NS).text += '\u0301'
            elif kind == 'oversized': props.find('w:sz', NS).set(q('val'), '80')
            else: ET.SubElement(props, q('position'), {q('val'): '2'})
            self.assertIsNone(flow_signature(files, paragraph))

    def test_mirrored_margins_use_document_settings_and_even_page_geometry(self):
        files, root = package(self.candidate)
        margins = root.find('w:body/w:sectPr/w:pgMar', NS)
        margins.set(q('left'), '1440'); margins.set(q('right'), '720')
        plain = document_columns(files, root)
        self.assertEqual(plain[0], plain[1])
        settings = ET.fromstring(files['word/settings.xml'])
        ET.SubElement(settings, q('mirrorMargins'), {q('val'): '1'})
        mirrored = document_columns({**files, 'word/settings.xml': ET.tostring(settings)}, root)
        self.assertEqual(mirrored[0][0][0], 72)
        self.assertEqual(mirrored[1][0][0], 36)
        self.assertEqual(mirrored[0][0][1] - mirrored[0][0][0], mirrored[1][0][1] - mirrored[1][0][0])
        self.assertNotEqual(plain, mirrored)

