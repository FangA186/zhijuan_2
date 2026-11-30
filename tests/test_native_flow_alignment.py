"""Question-start alignment adds only measured whitespace and rejects late overflow."""
from copy import deepcopy
from io import BytesIO
import unittest
from docx import Document
from services.reference_layout.native_flow_alignment import align_question_starts
from services.reference_layout.native_linebox_probe import package
from services.reference_layout.native_model import NS,q


class FlowAlignmentTests(unittest.TestCase):
    def fixture(self,delta):
        doc=Document();doc.add_paragraph('First');doc.add_paragraph('Second')
        out=BytesIO();doc.save(out)
        before={pid:{'first_flow':[0,0],'last_flow':[0,0],'flow_count':1,'first_top':top}
                for pid,top in [('xml-p1',200.),('xml-p2',100.)]}
        actual=deepcopy(before);actual['xml-p2']['first_top']+=delta
        regions=[{'paragraph_ids':['xml-p1']},{'paragraph_ids':['xml-p2']}]
        return out.getvalue(),before,actual,regions,['xml-p1','xml-p2']

    def test_source_proven_gap_is_added_without_changing_text(self):
        raw,before,actual,regions,ids=self.fixture(2.25)
        def measure(output):
            _,root=package(output)
            after=root.find('.//w:p/w:pPr/w:spacing',NS).get(q('after'))
            self.assertEqual(after,'245')  # Preserve the inherited 10pt after-spacing.
            self.assertEqual(root.xpath('//w:t/text()',namespaces=NS),['First','Second'])
            return deepcopy(before)
        _,_,report=align_question_starts(raw,before,actual,regions,ids,measure)
        self.assertEqual(report['failures'],[])
        self.assertEqual(report['corrections'][0]['added_after_twips'],45)

    def test_late_content_is_not_hidden_by_negative_spacing(self):
        raw,before,actual,regions,ids=self.fixture(-2.)
        def forbidden(_):self.fail('Must not rewrite an overflowing region')
        output,_,report=align_question_starts(raw,before,actual,regions,ids,forbidden)
        self.assertEqual(output,raw)
        self.assertEqual(report['corrections'],[])
        self.assertEqual(report['failures'][0]['code'],'QUESTION_REGION_POSITION_CHANGED')
