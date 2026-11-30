import unittest
from services.draft_first.worker import _checked_payload

class AskCitationsTests(unittest.TestCase):
    def test_citations_are_bound_to_current_document_and_sources(self):
        job={'job_kind':'draft_paper_operation','input':{'request':{'intent':'ASK'},'document':{'nodes':[{'node_id':'q1'}]},'sources':[{'id':'scope:0'}]}}
        result=_checked_payload(job,{'answer':'范围说明','citations':['q1','scope:0']})
        self.assertEqual(result['citations'],['q1','scope:0'])
        with self.assertRaises(ValueError):_checked_payload(job,{'answer':'说明','citations':['foreign']})
        with self.assertRaises(ValueError):_checked_payload(job,{'answer':'说明','citations':['scope:0'],'operations':[{'op':'delete_node'}]})
