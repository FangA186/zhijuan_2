"""Persistent candidate approvals fail closed until the trusted workflow exists."""
import os
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from services.api.routes.exam_review_routes import get_adjudications, submit_adjudication
from services.api.store import store


class AdjudicationPersistenceBoundaryTests(unittest.TestCase):
    def test_old_record_cannot_be_posted_to_persistent_candidate(self):
        with patch.dict(os.environ, {'DATABASE_URL': 'test-only-no-connection'}), \
             patch.object(store, 'submit_adjudication') as submit:
            with self.assertRaises(HTTPException) as caught:
                submit_adjudication({'item_id': 'q01', 'revision': {'question_revision_id': 'old'}})
            self.assertEqual(caught.exception.status_code, 501)
            submit.assert_not_called()

    def test_cached_or_persisted_records_are_not_exposed_as_current_approvals(self):
        with patch.dict(os.environ, {'DATABASE_URL': 'test-only-no-connection'}), \
             patch.object(store, '_refresh') as refresh, \
             patch.object(store, 'adjudications', {'q01': {'old': True}}):
            self.assertEqual(get_adjudications(), {})
            refresh.assert_called_once()
            self.assertEqual(store.adjudications, {'q01': {'old': True}})

    def test_local_mock_is_labeled_simulated(self):
        with patch.dict(os.environ, {'DATABASE_URL': ''}), patch.object(store, 'submit_adjudication'):
            response = submit_adjudication({'item_id': 'q01'})
        self.assertEqual(response['status'], 'SIMULATED')
