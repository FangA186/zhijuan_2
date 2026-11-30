"""Public-only edit validation retains immutable scores and never certifies answers."""
import copy
import unittest
from services.exam.student_revision import validate_student_edit
from services.exam.question_revisions import QuestionRevisionError
from tests.test_question_revisions import material_candidate


class StudentRevisionTests(unittest.TestCase):
    def setUp(self):
        self.candidate,self.slot=material_candidate()
        self.candidate.pop('private')
        self.slot.update(target_topic='阅读',spec_revision=1,plan_revision=1)
        self.spec={'subject':'语文','generation_mode':'student_only'}

    def validate(self, candidate):
        return validate_student_edit(candidate,self.slot,self.spec,'edit:2',[],[])

    def test_public_only_edit_remains_review_and_rebinds_revision(self):
        report=self.validate(self.candidate)
        self.assertEqual(report['overall_status'],'REVIEW')
        self.assertEqual(report['revision']['question_revision_id'],'edit:2')
        checks={c['rule_id']:c for c in report['rule_checks']}
        self.assertEqual(checks['BLIND_COMPARISON']['execution_status'],'NOT_RUN')

    def test_changed_score_is_rejected(self):
        changed=copy.deepcopy(self.candidate)
        changed['public']['children'][0]['score_x100']=200
        with self.assertRaises(QuestionRevisionError):self.validate(changed)

    def test_private_answers_cannot_enter_student_edit(self):
        changed=copy.deepcopy(self.candidate)
        changed['private']={'answers':[]}
        with self.assertRaises(QuestionRevisionError):self.validate(changed)
