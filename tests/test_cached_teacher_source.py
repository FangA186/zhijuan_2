import unittest
from copy import deepcopy
from tests.test_draft_render import content, scoring
from services.draft_first.cached_teacher_source import cached_teacher_source

class Conn:
    def __init__(self,job):self.job=job
    def execute(self,*args):return self
    def fetchall(self):return [(self.job,)]

class CacheTests(unittest.TestCase):
    def test_exact_input_only_and_no_aliasing(self):
        frozen={'content':content(),'scoring':scoring(),'spec':{},'assets':{},'confirmation_id':'confirmed'}
        prior={'job_id':'previous','input':deepcopy(frozen),'teacher_source':{'items':[{'node_id':'q1','answer':'A','rubric':'2分','review_status':'PASS'}]}}
        reused=cached_teacher_source(Conn(prior),'test',frozen)
        self.assertEqual(reused['teacher_source_reused_from'],'previous')
        reused['teacher_source']['items'].clear();self.assertEqual(len(prior['teacher_source']['items']),1)
        for key in frozen:
            changed=deepcopy(frozen);changed[key]={'version':2}
            self.assertEqual(cached_teacher_source(Conn(prior),'test',changed),{})

    def test_incomplete_saved_source_is_not_reused(self):
        frozen={'content':content(),'scoring':scoring(),'spec':{},'assets':{},'confirmation_id':'confirmed'}
        prior={'job_id':'bad','input':deepcopy(frozen),'teacher_source':{'items':[]}}
        self.assertEqual(cached_teacher_source(Conn(prior),'test',frozen),{})
