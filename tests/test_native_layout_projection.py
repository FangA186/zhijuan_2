"""Draft-only teacher status has no source, manifest, answer, or approval leakage."""
import copy
import unittest
from unittest.mock import Mock, patch

from services.reference_layout.native_manifest import digest
from services.workbench.native_projection import native_layout_projection
from services.workbench.snapshot import snapshot


class NativeLayoutProjectionTests(unittest.TestCase):
    def setUp(self):
        self.structure = {'version': 1}
        self.record = {'manifest': {'private_source': 'PRIVATE_SOURCE'},
            'asset_semantics': {'PRIVATE_IMAGE': {}}, 'question_slots': {'PRIVATE_BINDING': 'slot'},
            'system_validation': {'status': 'DRAFT_ONLY_READY', 'publication_approved': False,
                'structure_digest': digest(self.structure), 'source_sha256': 'PRIVATE_HASH'}}

    def test_allowlisted_status_never_projects_private_template_metadata(self):
        view = native_layout_projection(self.record, self.structure)
        self.assertEqual(view, {'status': 'DRAFT_ONLY_READY', 'publication_approved': False,
            'semantic_review': 'REVIEW', 'render_fit': 'NOT_RUN', 'generation_scope': 'student_only'})
        self.assertNotIn('PRIVATE', str(view))
        self.assertNotIn('LOCKED', str(view))

    def test_stale_or_wrong_certificate_is_not_ready(self):
        self.assertIsNone(native_layout_projection(None, self.structure))
        self.assertIsNone(native_layout_projection(self.record, {'version': 2}))
        for change in [{'status': 'LOCKED'}, {'publication_approved': True},
                {'structure_digest': 'old'}, {'publication_approved': None}]:
            record = copy.deepcopy(self.record)
            record['system_validation'].update(change)
            self.assertIsNone(native_layout_projection(record, self.structure))

    def test_session_api_snapshot_includes_safe_status_on_refresh(self):
        session = {'session_id': 's1', 'exam_id': 'e1', 'title': '草稿', 'version': 1,
            'updated_at': '2026-10-18', 'messages': [], 'files': [],
            'state': {'native_template': self.record, 'structure': self.structure}}
        repo = Mock(get=Mock(return_value=session), undoable=Mock(return_value=None))
        with patch('services.workbench.snapshot.WorkbenchRepository', return_value=repo), \
                patch('services.workbench.snapshot.SpecService.get_spec', return_value={}), \
                patch('services.workbench.guidance.derive_session_guidance', return_value={}):
            view = snapshot('s1')
            refresh = snapshot('s1')
        self.assertEqual(view['native_layout'], refresh['native_layout'])
        self.assertEqual(view['native_layout']['status'], 'DRAFT_ONLY_READY')
        self.assertNotIn('PRIVATE', str(view))
