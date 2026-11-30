from unittest import TestCase
from unittest.mock import patch
from services.draft_first.layout_metrics import page_metrics, review_context


class Metrics(TestCase):
    def test_footer_clearance_is_measured_not_inferred(self):
        pages=[{'width':500,'height':700,'lines':[
            {'text':'题干','bbox':[10,610,200,625]},
            {'text':'第1页 共1页','bbox':[220,650,280,660]}]}]
        with patch('services.draft_first.layout_metrics.extract_pdf_bbox',return_value=(pages,None)):
            result=page_metrics(b'fixture')
        self.assertEqual(result['pages'][0]['footer_clearance_pt'],25)
        self.assertNotIn('题干',str(result))

    def test_only_public_format_and_measured_geometry_enter_context(self):
        output=review_context({}, {'typography':{'body':{'size_pt':10.5,'rPr':'not-needed'}},
                                  'node_format':{'q':{'font_size_pt':11}}},{})
        self.assertNotIn('rPr',str(output))
        self.assertEqual(output['current_node_overrides']['q']['font_size_pt'],11)
