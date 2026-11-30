"""Explicit teacher titles reach both guidance planning paths."""
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from fastapi import HTTPException

from services.workbench.guidance_submission import submit_guidance_values
from tests.test_workbench_dynamic_structure_kind import structure
from tests.guidance_explicit_fixture import VALUES
from services.requirements.catalogue import catalogue, digest
from services.requirements.input import confirmed_epoch


class GuidanceTitleTests(unittest.TestCase):
    def setUp(self):
        self.stack = ExitStack()
        self.stack.enter_context(patch("services.workbench.guidance_submission.SpecService.get_spec", return_value={}))
        self.addCleanup(self.stack.close)
        self.repo = self.stack.enter_context(patch('services.workbench.guidance_submission.WorkbenchRepository'))
        self.advance = self.stack.enter_context(patch('services.workbench.guidance_submission.GenerationWorkflowService.advance'))
        self.stack.enter_context(patch('services.workbench.guidance_submission._resolve_material', return_value=('fake', '统编版《语文》')))
        self.stack.enter_context(patch('services.curriculum.scope_expander.resolve_curriculum_topics', return_value=['春']))
        self.stack.enter_context(patch('services.workbench.execution_runtime.execution_runtime', return_value={'ready': True}))
        self.tree = [{'id': 'u1', 'title': '第一单元'}]
        self.stack.enter_context(patch('services.curriculum.curriculum_service.repo.get_chapter_tree', return_value=self.tree))
        self.session = {'state': {}, 'session_id': 'test', 'exam_id': 'isolated', 'version': 1,
                        'structure': structure(('single_choice',))}
        self.repo.return_value.get.return_value = self.session

    def submit(self, values):
        fields = {**VALUES, **values}
        confirmation = {'job_id': 'fixture', 'values': fields, 'catalogue_hash': digest(catalogue(self.tree)),
                        'scope': {'topics': ['第一单元'], 'excluded_topics': []}, 'requirements': []}
        self.session['state']['requirements_confirmation'] = confirmation
        confirmation['epoch'] = confirmed_epoch(self.session, confirmation)
        submit_guidance_values('test', 1, {**fields, 'interpretation_id': 'fixture'}, True, True, 'test-key')

    def test_explicit_title_reaches_existing_workflow(self):
        self.submit({'title': ' 纠错4 '})
        self.assertEqual(self.advance.call_args.args[3]['changes']['title'], '纠错4')

    def test_explicit_title_survives_ai_completion_request(self):
        self.session['structure'] = structure((None,))
        self.submit({'title': '纠错4'})
        request = self.repo.return_value.admit_message.call_args.kwargs['template_completion']
        self.assertEqual(request['args']['changes']['title'], '纠错4')
        self.advance.assert_not_called()

    def test_invalid_explicit_titles_are_rejected_before_dispatch(self):
        for title in ('', '   ', '题' * 101, None, 42):
            with self.subTest(title=title):
                with self.assertRaises(HTTPException) as error:
                    self.submit({'title': title})
                self.assertEqual(error.exception.status_code, 422)
        self.advance.assert_not_called()
        self.repo.return_value.admit_message.assert_not_called()

    def test_omitted_title_preserves_existing_client_behavior(self):
        self.submit({})
        self.assertNotIn('title', self.advance.call_args.args[3]['changes'])

    def test_maximum_length_title_is_accepted(self):
        self.submit({'title': '题' * 100})
        self.assertEqual(len(self.advance.call_args.args[3]['changes']['title']), 100)
