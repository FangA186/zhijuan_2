import json
import tempfile
from pathlib import Path
from unittest import TestCase
from services.agent_runtime.dsh.session_tracker import SessionTurnTracker
from services.agent_runtime.dsh.session_log import read_terminal


class MultiStepUsage(TestCase):
    def test_live_and_recovery_sum_steps_once_including_cached_input(self):
        events=[{'type':'assistant/message','seq':i,'data':{'message':{'id':str(i),'content':[]},
                    'usage':{'inputTokens':10,'outputTokens':3,'cacheReadTokens':5}}} for i in (1,2)]
        events += [events[0],{'type':'turn/end','seq':3,'data':{'reason':{'kind':'completed',
                    'usage':{'inputTokens':30,'outputTokens':6,'totalTokens':36}}}}]
        tracker=SessionTurnTracker('s','s',lambda _:None)
        for e in events: tracker.handle('session.event',{'sessionId':'s','event':e})
        self.assertEqual(tracker.usage['total_tokens'],36)
        self.assertEqual(tracker.usage['prompt_tokens'],30)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'events.jsonl';path.write_text('\n'.join(json.dumps(e) for e in events))
            self.assertEqual(read_terminal(str(path),'s')['usage'],tracker.usage)
