import unittest
from services.draft_first.repository_confirmation import DraftConfirmationMixin

class DispositionTests(unittest.TestCase):
    def test_info_is_nonblocking_but_warnings_need_explicit_reason(self):
        DraftConfirmationMixin._check_dispositions([('review','REVIEW',{'issues':[{'issue_id':'a','severity':'INFO'}]})],[])
        review=[('review','REVIEW',{'issues':[{'issue_id':'a','severity':'WARNING'}]})]
        with self.assertRaises(ValueError):DraftConfirmationMixin._check_dispositions(review,[])
        DraftConfirmationMixin._check_dispositions(review,[{'review_id':'review','issue_id':'a','action':'ACCEPTED','reason':'验收样本明确知悉'}])
