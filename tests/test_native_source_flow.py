"""Source sections and private anchor probes preserve the actual reference flow."""
from io import BytesIO
import unittest
from docx import Document
from docx.enum.section import WD_SECTION_START
from lxml import etree as ET
from services.reference_layout.native_baseline import student_source_package
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_model import NS
from services.reference_layout.native_source_flow_probe import make_flow_probe


class SourceSectionBaselineTests(unittest.TestCase):
    def source(self):
        doc=Document();doc.add_paragraph('First source section')
        doc.add_section(WD_SECTION_START.NEW_PAGE);doc.add_paragraph('Second section')
        output=BytesIO();doc.save(output);return output.getvalue()

    def test_absent_student_section_preserves_all_original_boundaries(self):
        source=self.source();_,original=package(source)
        result=student_source_package(source,{'entries':[],'student_section_id':None})
        _,actual=package(result)
        def geometry(root):
            return [[(node.tag,{k:v for k,v in node.attrib.items() if 'rsid' not in k})
                     for node in section.iter()] for section in root.findall('.//w:sectPr',NS)]
        self.assertEqual(geometry(original),geometry(actual))
        self.assertEqual(len(actual.findall('.//w:sectPr',NS)),2)

    def test_explicit_student_section_still_selects_only_its_geometry(self):
        source=self.source();_,original=package(source)
        index=next(i for i,p in enumerate(original.findall('.//w:p',NS),1)
                   if p.find('w:pPr/w:sectPr',NS) is not None)
        result=student_source_package(source,{'entries':[],'student_section_id':f'xml-p{index}'})
        _,actual=package(result)
        self.assertEqual(len(actual.findall('.//w:sectPr',NS)),1)
        self.assertIsNotNone(actual.find('w:body/w:sectPr',NS))

    def test_private_probe_does_not_modify_text_or_create_textbox_markers(self):
        source=self.source();_,before=package(source)
        ids=[f'xml-p{i}' for i in range(1,len(before.findall('.//w:p',NS))+1)]
        probe,allowed=make_flow_probe(source,ids);_,actual=package(probe)
        self.assertEqual(before.xpath('//w:t/text()',namespaces=NS),actual.xpath('//w:t/text()',namespaces=NS))
        self.assertTrue(allowed)
        self.assertEqual(len(before.findall('.//w:sectPr',NS)),len(actual.findall('.//w:sectPr',NS)))
        with self.assertRaisesRegex(ValueError,'TOPOLOGY_CHANGED'):make_flow_probe(source,ids[:-1])


class QuestionRegionFlowTests(unittest.TestCase):
    def document(self,values):
        from docx.shared import Pt
        from docx.enum.text import WD_LINE_SPACING
        doc=Document()
        for value in values:
            p=doc.add_paragraph();p.paragraph_format.space_before=Pt(0)
            p.paragraph_format.space_after=Pt(0)
            p.paragraph_format.line_spacing_rule=WD_LINE_SPACING.EXACTLY
            p.paragraph_format.line_spacing=Pt(18)
            run=p.add_run(value);run.font.name='Arial';run.font.size=Pt(12)
        out=BytesIO();doc.save(out);return out.getvalue()

    def manifest(self):
        return {'entries':[{'paragraph_id':f'xml-p{i}','action':'replace','images':{},
                           'selectors':[f'q{1 if i<3 else 2}/prompt/{i}']}
                          for i in (1,2,3)]}

    def test_same_question_can_exchange_lines_without_changing_its_region(self):
        import services.api.settings
        from services.template_documents.source_conversion import docx_to_pdf
        from services.reference_layout.native_source_flow import preserve_question_flow
        long='alpha beta gamma delta '*25
        source=self.document([long,'Short option.','Next question.'])
        candidate=self.document(['Short prompt.',long,'Next question.'])
        result,report=preserve_question_flow(source,candidate,self.manifest(),
                                            ['xml-p1','xml-p2','xml-p3'],docx_to_pdf)
        self.assertEqual(report['status'],'APPLIED')
        self.assertEqual(report['regions'][0]['net_empty_flow_points'],0)
        _,before=package(candidate);_,after=package(result)
        self.assertEqual(before.xpath('//w:t/text()',namespaces=NS),after.xpath('//w:t/text()',namespaces=NS))

    def test_larger_question_region_is_rejected_without_shrinking_text(self):
        import services.api.settings
        from services.template_documents.source_conversion import docx_to_pdf
        from services.reference_layout.native_source_flow import preserve_question_flow,SourceFlowError
        source=self.document(['Short stem.','Short option.','Next question.'])
        candidate=self.document(['alpha beta gamma delta '*25,'Short option.','Next question.'])
        with self.assertRaises(SourceFlowError) as failure:
            preserve_question_flow(source,candidate,self.manifest(),['xml-p1','xml-p2','xml-p3'],docx_to_pdf)
        self.assertEqual(failure.exception.report['failures'][0]['code'],'QUESTION_REGION_CAPACITY')
        self.assertNotIn('alpha',str(failure.exception.report))


class SourceFlowFailureEvidenceTests(unittest.TestCase):
    def fixture(self):
        doc=Document();doc.add_paragraph('Question anchor')
        table=doc.add_table(rows=2,cols=1)
        table.cell(0,0).text='Header';table.cell(1,0).text='Row'
        out=BytesIO();doc.save(out)
        ids=['xml-p1','xml-p2','xml-p3']
        manifest={'entries':[{'paragraph_id':pid,'selectors':[f'q1/prompt/{i}'],
                             'action':'replace','images':{}} for i,pid in enumerate(ids)]}
        facts={pid:{'line_count':1,'height':18.,'uniform_height':True,
                    'first_flow':[0,0],'last_flow':[0,0],'flow_count':1,'last_bottom':100.} for pid in ids}
        return out.getvalue(),ids,manifest,facts

    def execute(self,snapshots):
        from unittest.mock import patch
        from services.reference_layout.native_source_flow import preserve_question_flow
        data,ids,manifest,_=self.fixture()
        with patch('services.reference_layout.native_source_flow.make_flow_probe',return_value=(data,set(ids))), \
             patch('services.reference_layout.native_source_flow.unchanged_probe'), \
             patch('services.reference_layout.native_source_flow.exact_flow_steps',return_value={}), \
             patch('services.reference_layout.native_source_flow.flow_line_facts',side_effect=snapshots), \
             patch('services.reference_layout.native_source_flow.image_flow_failures',return_value=[]):
            return preserve_question_flow(data,data,manifest,ids,lambda value:b'pdf-fixture')

    def test_missing_measurements_cannot_be_treated_as_one_line(self):
        from services.reference_layout.native_source_flow import SourceFlowError
        with self.assertRaises(SourceFlowError) as failure:self.execute([{},{}])
        self.assertTrue(any(row['code']=='SOURCE_FLOW_MEASUREMENT_MISSING' for row in failure.exception.report['failures']))

    def test_last_table_row_drifting_page_fails_even_when_question_anchor_matches(self):
        from copy import deepcopy
        from services.reference_layout.native_source_flow import SourceFlowError
        _,_,_,before=self.fixture();after=deepcopy(before);after['xml-p3']['first_flow']=[1,0]
        with self.assertRaises(SourceFlowError) as failure:self.execute([before,after,after])
        self.assertTrue(any(row['code']=='SOURCE_TABLE_CELL_FLOW_CHANGED' for row in failure.exception.report['failures']))


class SourceFlowLineFactTests(unittest.TestCase):
    def annotated_pdf(self,rectangles,pid='xml-p1'):
        from pypdf import PdfWriter
        from pypdf.generic import (ArrayObject,DictionaryObject,FloatObject,NameObject,
                                   TextStringObject)
        writer=PdfWriter();writer.add_blank_page(width=612,height=792)
        annotations=ArrayObject()
        for rect in rectangles:
            annotations.append(writer._add_object(DictionaryObject({
                NameObject('/Type'):NameObject('/Annot'),NameObject('/Subtype'):NameObject('/Link'),
                NameObject('/Rect'):ArrayObject([FloatObject(value) for value in rect]),
                NameObject('/A'):DictionaryObject({NameObject('/S'):NameObject('/URI'),
                    NameObject('/URI'):TextStringObject(f'urn:zhijuan-source-flow:{pid}')})})))
        writer.pages[0][NameObject('/Annots')]=annotations
        output=BytesIO();writer.write(output);return output.getvalue()

    def facts(self,pdf):
        from services.reference_layout.native_source_flow_probe import flow_line_facts
        return flow_line_facts(pdf,{'xml-p1'},{0:[(0.,612.)],1:[(0.,612.)]})['xml-p1']

    def test_descender_box_wrapped_lines_count_two_rows(self):
        # LibreOffice stacks per-line link boxes contiguously; a descender line
        # overshoots below its row, so the exact bottom grid fails.
        pdf=self.annotated_pdf([(60.9,544.0,113.5,565.4),(60.9,565.4,538.7,584.0)])
        facts=self.facts(pdf)
        self.assertEqual(facts['line_count'],2)
        self.assertTrue(facts['uniform_height'])
        self.assertAlmostEqual(facts['height'],18.6)

    def test_merged_or_oversized_boxes_stay_unproven(self):
        # One box tall enough to span several rows cannot prove per-line counts.
        pdf=self.annotated_pdf([(60.9,565.4,538.7,584.0),(60.9,504.0,538.7,565.4)])
        facts=self.facts(pdf)
        self.assertEqual(facts['line_count'],1)
        self.assertFalse(facts['uniform_height'])

    def test_merged_boxes_keep_line_count_unproven_and_offer_estimate(self):
        pdf=self.annotated_pdf([(60.9,565.4,538.7,584.0),(60.9,504.0,538.7,565.4)])
        facts=self.facts(pdf)
        self.assertEqual(facts['line_count'],1)
        self.assertFalse(facts['uniform_height'])
        self.assertGreaterEqual(facts.get('estimated_line_count',0),2)

    def test_same_line_boxes_still_count_one_row(self):
        pdf=self.annotated_pdf([(60.9,565.4,200.0,584.0),(210.0,565.4,538.7,584.0)])
        facts=self.facts(pdf)
        self.assertEqual(facts['line_count'],1)
        self.assertTrue(facts['uniform_height'])

    def test_top_grid_rows_rejects_gaps_and_bad_pitch(self):
        from services.reference_layout.native_source_flow_probe import _top_grid_rows
        first=(60.9,565.4,538.7,584.0);second=(60.9,544.0,113.5,565.4)
        self.assertEqual(_top_grid_rows([second,first],18.65),2)
        gap=(60.9,508.0,113.5,528.9)
        self.assertIsNone(_top_grid_rows([gap,first],18.65))
        self.assertIsNone(_top_grid_rows([second,first],0.5))
        self.assertIsNone(_top_grid_rows([first],18.65))
