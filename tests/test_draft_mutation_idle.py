import unittest
from services.draft_first.repository_base import DraftRepositoryBase
from services.workbench.repository import WorkbenchConflict

class Connection:
    def __init__(self,status):self.status=status
    def execute(self,*args):return self
    def fetchone(self):return (self.status,)

class DraftIdleTests(unittest.TestCase):
    def test_running_and_unknown_block_fresh_mutations(self):
        repo=object.__new__(DraftRepositoryBase)
        for status in ['QUEUED','RUNNING','RECONCILING']:
            with self.assertRaises(WorkbenchConflict):repo._assert_idle(Connection(status),{'task':{'id':'current'}})
        for status in ['COMPLETED','FAILED','PAUSED','CANCELLED']:
            repo._assert_idle(Connection(status),{'task':{'id':'current'}})
