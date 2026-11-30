import threading
import time
import unittest
from reference_code.adapter_contract import RunResult
from services.exam.generation_context import GenerationContext
from services.api.job_run_events import apply_run_event


class EventBridgeTests(unittest.TestCase):
    def test_dsh_events_bind_same_native_session_and_usage(self):
        events=[]
        class Adapter:
            def run_stage(self, request, emit, cancelled):
                emit({'event':'run_admitted','engine':'deepseek_harness','session_id':request.task_ref})
                emit({'event':'run_completed','engine':'deepseek_harness','session_id':request.task_ref,
                      'finish_reason':'completed','output_valid':True,
                      'usage':{'prompt_tokens':7,'completion_tokens':3,'total_tokens':10}})
                return RunResult('SUCCEEDED',{'script':'A test listening passage sufficient for this unit.'},(),{},None)
        ctx=GenerationContext(Adapter(),{}, {'slot_id':'slot'},'q','exam',{'author':'job:slot:author'},events.append,lambda:False)
        ctx.student_only=True;ctx.run('listening_material',{},'teacher_listening_material')
        job={'job_id':'job','slots':[]};slot={'slot_id':'slot'}
        for event in events:apply_run_event(job,slot,event)
        row=job['run_refs']['slot']['listening_material']
        self.assertEqual(row['run_id'],'job:slot:listening_material')
        self.assertEqual(row['usage']['total_tokens'],10)
        apply_run_event(job,slot,{'event':'activity','phase':'listening_material','attempt':0,
                                'task_ref':'job:slot:listening_material','data':{'event':'run.status','status':'idle'}})
        self.assertEqual(row['state'],'completed')

    def test_callbacks_cannot_race_the_repository_version_fence(self):
        active=0;maximum=0
        def record(event):
            nonlocal active,maximum
            active+=1;maximum=max(maximum,active);time.sleep(.01);active-=1
        ctx=GenerationContext(None,{}, {},'q','exam',None,record,lambda:False)
        threads=[threading.Thread(target=lambda:ctx.event('author','activity')) for _ in range(8)]
        for t in threads:t.start()
        for t in threads:t.join()
        self.assertEqual(maximum,1)
