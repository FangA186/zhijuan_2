"""Actual PostgreSQL provenance and queued-job boundaries, restricted to the fresh test DB."""
import copy
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from services.template_search.confirmations import TemplateConfirmations
from services.template_search.generation import get_for_generation
from services.template_search.job_repository import TemplateSearchJobRepository
from services.template_search.policy import SearchDisabled, UploadedReferenceRequired
from services.template_search.records import TemplateRecords
from services.template_search.repository import TemplateRepository
from services.template_search.storage import TemplateFileStore
from services.template_search.worker import run_search_job
from tests.integration.question_revision_fixture import repository


@unittest.skipUnless(os.getenv('ZHIJUAN_TEST_DATABASE_URL'), 'explicit disposable PostgreSQL DSN required')
class UploadPolicyPostgresTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = repository()
        with cls.base.psycopg.connect(cls.base.dsn) as conn:
            assert conn.execute('SELECT current_database()').fetchone()[0] == 'zhijuan_dev08_review_20261005'
            conn.execute(Path('database/006_templates_and_search.sql').read_text())
        cls.templates = TemplateRepository(jobs=cls.base)

    def test_uploaded_original_can_confirm_but_search_and_forged_client_source_cannot(self):
        fixture = json.loads(Path('tests/fixtures/dev08-template-snapshot.json').read_text())
        curriculum = fixture['curriculum']
        region = fixture['confirmed_template']['target_region']
        with tempfile.TemporaryDirectory() as directory:
            records = TemplateRecords(self.templates, TemplateFileStore(Path(directory)))
            with patch('services.template_search.records.validate_search_context', return_value=curriculum):
                uploaded = records.create_upload([('synthetic.pdf', Path(
                    'tests/fixtures/dev08-astra-complete-synthetic.pdf').read_bytes())],
                    target_region=region, source_region=None, curriculum=curriculum, purpose='review')
            self.assertTrue(uploaded['complete'])
            payload = {'template_version': 1, 'structure_version': 1, 'target_region': region,
                       'source_completeness_acknowledged': True}
            confirmed = TemplateConfirmations(self.templates).confirm(uploaded['template_id'], payload)
            with patch('services.template_search.generation.validate_search_context', return_value=curriculum):
                current = get_for_generation(self.templates, confirmed, region=region,
                                             curriculum=curriculum, purpose='review')
            self.assertEqual(current['source_kind'], 'upload')
            historical = self.templates.get_template(uploaded['template_id'])
            historical.update(template_id=str(uuid4()), source_kind='search', candidate_eligible=True)
            self.templates.save_version(historical['template_id'], historical)
            with self.assertRaises(UploadedReferenceRequired):
                TemplateConfirmations(self.templates).confirm(historical['template_id'], {**payload, 'source_kind': 'upload'})
            old_confirmation = {**confirmed, 'confirmation_id': str(uuid4()),
                'template_id': historical['template_id'], 'curriculum': curriculum, 'purpose': 'review',
                'corrections': {}}
            self.templates.create_confirmation(old_confirmation)  # Simulate a retained pre-policy confirmation.
            with patch('services.template_search.generation.validate_search_context', return_value=curriculum), \
                 self.assertRaises(UploadedReferenceRequired):
                get_for_generation(self.templates, {**old_confirmation, 'source_kind': 'upload'},
                                   region=region, curriculum=curriculum, purpose='review')
            self.assertEqual(self.templates.get_template(historical['template_id'])['source_kind'], 'search')

    def test_real_queued_job_does_not_start_runtime_and_keeps_unknown_usage(self):
        jobs = TemplateSearchJobRepository(jobs=self.base)
        for external in (False, True):
            job_id = str(uuid4())
            job = {'job_id': job_id, 'exam_id': 'template-search:' + job_id, 'job_kind': 'template_search',
                   'status': 'QUEUED', 'version': 1, 'usage': {'hermes': {'total_tokens': 7}},
                   'usage_status': 'unknown', 'stop_requested': False}
            if external:
                job['hermes_run_id'] = 'run_existing_' + uuid4().hex
            with self.base.psycopg.connect(self.base.dsn) as conn:
                conn.execute('INSERT INTO generation_jobs VALUES (%s,%s::jsonb)', (job['exam_id'], json.dumps(job)))
                conn.execute('INSERT INTO exam_template_search_counters(job_id) VALUES (%s)', (job_id,))
            with patch('services.template_search.worker.HermesTemplateSearchRuntime') as runtime:
                run_search_job(job_id, repository=self.base)
            runtime.assert_not_called()
            current = jobs.get(job_id)
            self.assertEqual(current['status'], 'RECONCILING' if external else 'CANCELLED')
            self.assertEqual(current['usage'], job['usage'])
            self.assertEqual(current['usage_status'], 'unknown')
            with self.assertRaises(SearchDisabled):
                jobs.reserve(job_id, 'new-call', 'read', 'provider')
            self.assertEqual(jobs.counts(job_id), {'searches': 0, 'reads': 0})
            self.assertEqual(jobs.calls(job_id), [])
