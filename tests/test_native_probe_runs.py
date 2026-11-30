"""Probe links must not split identical source shaping runs or erase boundaries."""
from io import BytesIO
import unittest
from docx import Document
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_model import NS
from services.reference_layout.native_source_flow_probe import make_flow_probe


class ProbeRunTests(unittest.TestCase):
    def probe(self, values, *, split=False):
        document = Document()
        paragraph = document.add_paragraph()
        for value, bold in values:
            paragraph.add_run(value).bold = bold
        stream = BytesIO()
        document.save(stream)
        before = package(stream.getvalue())[1]
        raw, allowed = make_flow_probe(stream.getvalue(), ['xml-p1'], ['xml-p1'] if split else [])
        after = package(raw)[1]
        self.assertEqual(before.xpath('//w:t/text()', namespaces=NS),
                         after.xpath('//w:t/text()', namespaces=NS)) if not split else None
        return after.findall('.//w:hyperlink', NS)

    def test_equal_styles_share_shaping_span_without_merging_runs(self):
        links = self.probe([('为平', False), ('行四边形', False)])
        self.assertEqual(len(links), 1)
        self.assertEqual(len(links[0]), 2)

    def test_different_styles_remain_separate(self):
        self.assertEqual(len(self.probe([('甲', False), ('乙', True)])), 2)

    def test_unlinked_space_is_not_removed_or_reparented(self):
        self.assertEqual(len(self.probe([('甲', False), (' ', False), ('乙', False)])), 2)

    def test_character_refinement_remains_separate(self):
        self.assertEqual(len(self.probe([('甲乙', False)], split=True)), 2)


class AnnotationBandTests(unittest.TestCase):
    def test_touching_variable_height_lines_have_proven_count_only(self):
        from services.reference_layout.native_probe_runs import contiguous_band_count
        rows=[(0,655.157,10,672.207),(11,655.157,30,672.207),(0,638.407,30,655.157)]
        self.assertEqual(contiguous_band_count(rows),2)

    def test_gaps_overlaps_and_merged_annotations_remain_unproven(self):
        from services.reference_layout.native_probe_runs import contiguous_band_count
        for rows in [[(0,20,10,40),(0,0,10,18)],[(0,20,10,40),(0,0,10,22)],
                     [(0,0,10,40),(11,20,30,40)],[(0,20,10,40)]]:
            with self.subTest(rows=rows):self.assertIsNone(contiguous_band_count(rows))
