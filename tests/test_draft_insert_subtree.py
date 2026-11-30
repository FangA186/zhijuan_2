from unittest import TestCase
from tests.test_draft_render import content
from tests.draft_fixture import node
from services.draft_first.document import apply_proposal
from services.draft_first.validation import DraftValidationError


class InsertSubtree(TestCase):
    def proposal(self):
        return {'intent':'MODIFY','base_content_revision':1,'target_node_ids':['s1'],
            'operations':[{'op':'insert_node','node':node('new-q','question','s1',1,'新题')},
                          {'op':'insert_node','node':node('new-answer','answer_space','new-q',0,'________')}]}

    def test_new_parent_can_receive_its_own_answer_space_atomically(self):
        result=apply_proposal(content(),self.proposal())
        self.assertTrue(any(n['node_id']=='new-answer' for n in result['document']['nodes']))
        self.assertEqual(result['document']['revision'],2)

    def test_inserting_a_node_does_not_authorize_existing_siblings(self):
        p=self.proposal();p['operations'].append({'op':'replace_text','node_id':'q1','text':'不可越界'})
        with self.assertRaisesRegex(DraftValidationError,'outside target scope'):
            apply_proposal(content(),p)

    def test_existing_id_collision_cannot_escalate_scope(self):
        p=self.proposal();p['operations'][0]['node']['node_id']='q1'
        with self.assertRaisesRegex(DraftValidationError,'already exists'):
            apply_proposal(content(),p)
