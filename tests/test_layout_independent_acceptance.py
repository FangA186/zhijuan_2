"""Independent regressions: preserve repair history across rounds and admissions."""
from contextlib import ExitStack
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import MagicMock, patch

from services.draft_first.layout_review_loop import reviewed_layout
from services.draft_first.repository_base import DraftRepositoryBase
from services.draft_first.repository_layout import DraftLayoutMixin
from services.workbench.repository import WorkbenchConflict
from tests import test_layout_visual_chain as fixtures
from tests.test_layout_review_loop import EDIT


class IndependentLayoutAcceptance(TestCase):
    def test_all_round_audits_survive_final_pass(self):
        job, content, compiled, jobs, drafts, output, update = fixtures.Chain().build()
        first = deepcopy(fixtures.PASS_PAYLOAD)
        first.update(status='REVIEW', tool_edits=EDIT,
                     issues=[{'page': 1, 'message': 'spacing', 'source': 'AI'}])
        first['tool_audit']['calls'] = [{'name': 'write', 'arguments_sha256': '1' * 64}]
        first['tool_audit']['layout_file_written'] = True
        second = deepcopy(fixtures.PASS_PAYLOAD)
        second['tool_audit']['calls'] = [{'name': 'read_image', 'arguments_sha256': '2' * 64}]
        runtime = fixtures.Runtime()
        payloads = iter([first, second])
        original_run = runtime.run

        def run(*args):
            runtime.payload = next(payloads)
            return original_run(*args)

        runtime.run = run

        def render(_job, _data, _source, sealed, _store):
            return {**output, 'compiled': sealed, 'candidate_sha256': 'b' * 64}

        with patch('services.draft_first.layout_review_inputs._page_count', return_value=1), \
             patch('services.draft_first.layout_visual_review.build_vision_inputs', return_value=[]), \
             patch('services.draft_first.layout_review_loop.build_preview', side_effect=render):
            reviewed_layout(job, {'content': content}, b'', compiled, output,
                            SimpleNamespace(root=None), runtime, update,
                            lambda event: None, jobs, 'j', drafts)
        self.assertEqual(runtime.calls, ['j:draft:1', 'j:draft:2'])
        self.assertEqual(drafts.finished['status'], 'COMPLETED')
        self.assertEqual(drafts.finished['result']['visual_review']['applied_repair_rounds'], 1)
        self.assertEqual(len(drafts.finished['result']['review_audit']), 2,
                         'Final PASS must retain the actual repair tool audit')

    def test_fresh_admission_cannot_reset_paused_same_content_budget(self):
        # Execute real admission and idle guard; only storage/SQL boundaries are fake.
        conn = MagicMock()
        conn.__enter__.return_value = conn
        conn.execute.return_value.fetchone.return_value = ('PAUSED',)
        db = SimpleNamespace(connect=lambda _dsn: conn)
        repo = DraftLayoutMixin()
        repo.dsn, repo.psycopg = 'isolated-fake', db
        repo.hash = DraftRepositoryBase.hash
        repo._assert_idle = DraftRepositoryBase._assert_idle.__get__(repo)
        repo._lock = lambda *args: None
        repo._prior = lambda *args: None
        repo._session = lambda *args, **kwargs: ('exam', 9, {
            'draft_layout_job_id': 'paused-job',
            'task': {'id': 'paused-job', 'status': 'PAUSED'}, 'files': []})
        repo._draft = lambda *args, **kwargs: ({}, 1, 0)
        repo._content = lambda *args: {'revision': 1, 'nodes': []}
        inserted = []
        repo._insert_job = lambda _conn, job: inserted.append(job)
        repo._save_state = lambda *args: None
        repo._command = lambda *args: None
        with ExitStack() as stack:
            for name, value in (
                ('services.draft_first.input._reference_docx', (b'source', {})),
                ('services.draft_first.layout_source.layout_structure', {}),
                ('services.draft_first.layout_source.validate_layout_source', None),
                ('services.draft_first.layout_profile.build_layout_preferences', {}),
                ('services.template_search.storage.TemplateFileStore',
                 SimpleNamespace(save=lambda *args: {'sha256': 'a' * 64})),
            ):
                stack.enter_context(patch(name, return_value=value))
            try:
                repo.admit_layout('s', 9, 'fresh-key', authorize_model=True)
            except WorkbenchConflict:
                self.assertEqual(inserted, [])
                return
        self.assertEqual(len(inserted), 1)
        self.assertGreaterEqual(inserted[0].get('repair_rounds', 0), 2,
                                'New admission must reject pause bypass or inherit its budget')
