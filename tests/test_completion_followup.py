import copy
import unittest
from unittest.mock import Mock, patch
from services.workbench.completion_followup import advance_after_completion
from services.workbench.repository import WorkbenchConflict


class CompletionFollowupTests(unittest.TestCase):
    def fixture(self):
        session={'version':4,'state':{'structure':{'version':2},'task':{'id':'job'},
                                    'workflow':{'authorization':'old'}}}
        job={'job_id':'job','session_id':'session','message_id':'message','base_spec_revision':0}
        request={'args':{'changes':{'material_id':'book','taught_scope':{'topics':['a']*41}}},
                 'teacher_text':'confirmed test requirements'}
        return session,job,request

    def test_downstream_spec_failure_keeps_saved_completion_and_input_for_correction(self):
        session,job,request=self.fixture();before=copy.deepcopy(request)
        workbench=Mock(get=Mock(return_value=session))
        with patch('services.workbench.completion_followup.GenerationWorkflowService.advance',
                   side_effect=ValueError('sections.0.topics is too long')), \
             patch('services.workbench.command_worker._replace') as update:
            result=advance_after_completion(Mock(),workbench,session,job,request)
        self.assertEqual(result[0],'APPLIED')
        self.assertEqual(result[3]['status'],'COMPLETED')
        saved=workbench.save_workflow.call_args.args[2]
        self.assertEqual(saved['draft'],request['args']['changes'])
        self.assertNotIn('authorization',saved)
        self.assertEqual(saved['stage'],'specification')
        self.assertEqual(session['state']['structure'],{'version':2})
        self.assertEqual(request,before)
        self.assertTrue(update.call_args.kwargs['completion_saved'])

    def test_newer_structure_is_not_overwritten_by_followup_failure(self):
        session,job,request=self.fixture()
        current=copy.deepcopy(session);current['state']['structure']['version']=3
        workbench=Mock(get=Mock(return_value=current))
        with patch('services.workbench.completion_followup.GenerationWorkflowService.advance',side_effect=ValueError('bad spec')):
            with self.assertRaises(WorkbenchConflict):
                advance_after_completion(Mock(),workbench,session,job,request)
        workbench.save_workflow.assert_not_called()


if __name__=='__main__':unittest.main()
