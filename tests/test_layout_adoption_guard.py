from copy import deepcopy
from hashlib import sha256
from types import SimpleNamespace
from unittest import TestCase
from services.draft_first.layout_adoption_guard import assert_reviewed_artifact
from services.workbench.repository import WorkbenchConflict


class AdoptionGuard(TestCase):
    def test_only_current_review_and_bytes_can_be_adopted(self):
        digest=sha256(b'candidate').hexdigest()
        job={'result':{'candidate_sha256':digest,'visual_review':{'candidate_sha256':digest,'content_revision':1},
             'previews':[{'media_type':'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                          'sha256':digest,'storage_key':'current'}]}}
        store=SimpleNamespace(read=lambda _:b'candidate')
        assert_reviewed_artifact(job,1,store)
        with self.assertRaises(WorkbenchConflict): assert_reviewed_artifact(job,2,store)
        with self.assertRaises(WorkbenchConflict): assert_reviewed_artifact(job,1,SimpleNamespace(read=lambda _:b'changed'))
        changed=deepcopy(job);changed['result']['visual_review']['candidate_sha256']='b'*64
        with self.assertRaises(WorkbenchConflict): assert_reviewed_artifact(changed,1,store)

    def test_teacher_readiness_uses_settled_files_and_keeps_the_visual_verdict(self):
        from services.draft_first.canonical_student_word import DOCX_MEDIA, PDF_MEDIA, STRATEGY
        from services.draft_first.layout_adoption_guard import preview_ready_for_teacher

        digest = sha256(b'candidate').hexdigest()
        result = {'candidate_sha256': digest, 'compiled': {'strategy': STRATEGY},
                  'quality': {'status': 'PASS'},
                  'previews': [{'media_type': DOCX_MEDIA, 'sha256': digest},
                               {'media_type': PDF_MEDIA, 'sha256': sha256(b'pdf').hexdigest()}],
                  'visual_review': {'candidate_sha256': digest, 'content_revision': 2}}
        job = {'input': {'content': {'revision': 2}}, 'result': result}
        for status, verdict in [('FAILED', 'REVIEW'), ('PAUSED', 'PAUSED'), ('COMPLETED', 'REVIEW')]:
            job['status'] = status
            result['visual_review']['status'] = verdict
            self.assertTrue(preview_ready_for_teacher(job))
            self.assertEqual(result['visual_review']['status'], verdict)
        for status in ('RUNNING', 'RECONCILING', 'CANCELLED'):
            self.assertFalse(preview_ready_for_teacher({**job, 'status': status}))
        for change in ({'quality': {'status': 'FAIL'}}, {'previews': result['previews'][:1]},
                       {'candidate_sha256': 'f' * 64}, {'compiled': {}}, {'visual_review': {}}):
            self.assertFalse(preview_ready_for_teacher({**job, 'result': {**result, **change}}))
