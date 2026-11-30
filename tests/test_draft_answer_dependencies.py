from copy import deepcopy
from unittest import TestCase
from tests.test_draft_render import content,scoring
from tests.test_cached_teacher_source import Conn
from services.draft_first.cached_teacher_source import cached_teacher_source


class Dependencies(TestCase):
    def test_layout_only_reconfirmation_preserves_answers(self):
        before={'content':content(),'scoring':scoring(),'spec':{'title':'卷','layout_preferences':{'source':'standard_draft_v1'}},'assets':{},'confirmation_id':'old'}
        before['scoring']['status']='CUSTOMER_CONFIRMED'
        after=deepcopy(before);after['spec']['layout_preferences']={'source':'reference_major_layout_v1','binding_hash':'new'}
        after['scoring']['revision']=99;after['confirmation_id']='new'
        job={'job_id':'old','input':before,'teacher_source':{'items':[{'node_id':'q1','answer':'A','rubric':'2分','review_status':'PASS'}]}}
        self.assertEqual(cached_teacher_source(Conn(job),'sid',after)['teacher_source_reused_from'],'old')
        for field in ['duration_minutes','title']:
            changed=deepcopy(after);changed['spec'][field]='changed'
            self.assertFalse(cached_teacher_source(Conn(job),'sid',changed))
        changed=deepcopy(after);changed['scoring']['items'][0]['points_x100']=300
        self.assertFalse(cached_teacher_source(Conn(job),'sid',changed))
