import unittest
from services.draft_first.repository_read import DraftReadMixin

class ArtifactVisibilityTests(unittest.TestCase):
    def test_ready_only_for_exact_current_content_and_score(self):
        row=['id','student_pdf','student','READY',2,2]
        self.assertEqual(DraftReadMixin._artifact_status(row,2,2),'READY')
        self.assertEqual(DraftReadMixin._artifact_status(row,3,2),'STALE')
        self.assertEqual(DraftReadMixin._artifact_status(row,2,3),'STALE')
        row[3]='FAILED';self.assertEqual(DraftReadMixin._artifact_status(row,3,2),'FAILED')
