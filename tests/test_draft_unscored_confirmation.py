import unittest,json
from services.draft_first.repository_confirmation import DraftConfirmationMixin
from services.requirements.catalogue import digest
from tests.test_draft_render import content

class Connection:
    def execute(self,sql,args):self.args=args

class UnscoredTests(unittest.TestCase):
    def test_unscored_allocates_new_revision_instead_of_zero_pointer(self):
        repository=DraftConfirmationMixin();repository.hash=digest
        conn=Connection()
        revision=repository._confirm_unscored(conn,'test',content(),4)
        self.assertEqual(revision,5)
        plan=json.loads(conn.args[3]);self.assertEqual(plan['status'],'NOT_APPLICABLE')
        self.assertEqual(plan['items'],[]);self.assertIsNone(plan['target_total_score_x100'])
