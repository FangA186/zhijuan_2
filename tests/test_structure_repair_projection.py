"""Repair eligibility belongs only to the current session task and source."""
import unittest
from unittest.mock import Mock, patch
from services.workbench.snapshot import snapshot


class StructureRepairProjectionTests(unittest.TestCase):
    def project(self, *, template='template', parent='parent', session='session'):
        data = {'session_id': 'session', 'exam_id': 'session', 'title': '试卷', 'version': 2,
            'updated_at': 'now', 'state': {'task': {'id': 'parent', 'status': 'FAILED'}},
            'messages': [], 'files': [{'id': 'file', 'kind': 'original', 'template_id': template,
                'media_type': 'image/png', 'status': 'READY'}]}
        job = {'job_id': 'parent', 'job_kind': 'template_parse', 'status': 'FAILED',
            'workbench_session_id': session, 'template_id': 'template'}
        eligibility = {'eligible': True, 'attempted': False, 'parent_job_id': parent, 'reason': '可申请'}
        with patch('services.workbench.snapshot.WorkbenchRepository',
                   return_value=Mock(get=Mock(return_value=data), undoable=Mock(return_value=None))), \
             patch('services.workbench.snapshot.PostgresJobRepository',
                   return_value=Mock(get_by_job_id=Mock(return_value=job))), \
             patch('services.workbench.snapshot.SpecService.get_spec', return_value=None), \
             patch('services.workbench.structure_repair.repair_eligibility', return_value=eligibility):
            return snapshot('session')['structure_repair']

    def test_current_failed_parse_gets_backend_eligibility(self):
        self.assertTrue(self.project()['eligible'])

    def test_stale_source_or_parent_is_disabled(self):
        self.assertFalse(self.project(template='new-source')['eligible'])
        self.assertFalse(self.project(parent='old-parent')['eligible'])

    def test_other_session_gets_no_repair_projection(self):
        self.assertIsNone(self.project(session='other'))
