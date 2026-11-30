"""PostgreSQL job-binding race checks; requires the dedicated DEV-08 test database."""
from __future__ import annotations

import os
import uuid
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from services.api.repositories import PostgresJobRepository
from services.template_search.job_repository import SearchLeaseBusy, TemplateSearchJobRepository
from services.template_search.tools import TemplateSearchTools


DSN = os.getenv("ZHIJUAN_TEST_DATABASE_URL", "")


@unittest.skipUnless(DSN, "dedicated isolated PostgreSQL database required")
@patch('services.template_search.policy.SEARCH_ENABLED', True)  # Dormant history tests only.
class TemplateSearchJobBindingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = PostgresJobRepository(DSN)
        cls.jobs = TemplateSearchJobRepository(jobs=cls.base)
        with cls.base.psycopg.connect(DSN) as conn:
            if not conn.execute("SELECT to_regclass('exam_template_search_counters')").fetchone()[0]:
                raise unittest.SkipTest("database/006_templates_and_search.sql is not applied")
            active = conn.execute("SELECT 1 FROM generation_jobs WHERE snapshot->>'job_kind'='template_search' "
                                  "AND snapshot->>'status'=ANY(%s) LIMIT 1",
                                  (["QUEUED", "RUNNING", "RECONCILING"],)).fetchone()
            if active:
                raise unittest.SkipTest("an active search lease already exists")

    def setUp(self):
        self.ids = [str(uuid.uuid4()), str(uuid.uuid4())]
        now = datetime.now(timezone.utc)
        self.jobs.admit(self._job(self.ids[0], now))

    def tearDown(self):
        with self.base.psycopg.connect(DSN) as conn, conn.transaction():
            for job_id in self.ids:
                conn.execute("DELETE FROM exam_template_search_tool_calls WHERE job_id=%s", (job_id,))
                conn.execute("DELETE FROM exam_template_search_counters WHERE job_id=%s", (job_id,))
                conn.execute("DELETE FROM generation_job_outbox WHERE job_id=%s", (job_id,))
                conn.execute("DELETE FROM generation_jobs WHERE snapshot->>'job_id'=%s", (job_id,))

    @staticmethod
    def _job(job_id, now):
        return {"job_id": job_id, "exam_id": f"template-search:{job_id}", "job_kind": "template_search",
            "request_key": f"test:{job_id}", "request_hash": "fixture", "status": "QUEUED", "version": 1,
            "created_at": now.isoformat(), "updated_at": now.isoformat(),
            "deadline_utc": (now + timedelta(seconds=180)).isoformat(), "provider": "deepseek_anthropic",
            "search_model_id": "deepseek-flash", "search_context": {}, "activity": [], "stop_requested": False}

    def test_duplicate_outbox_delivery_claims_job_once(self):
        job_id = self.ids[0]
        self.assertEqual(self.jobs.claim(job_id)["status"], "RUNNING")
        self.assertIsNone(self.jobs.claim(job_id))

    def test_late_call_from_terminal_job_cannot_spend_new_job_budget(self):
        job_a, job_b = self.ids
        current = self.jobs.get(job_a)
        current.update(status="RUNNING", version=current["version"])
        self.jobs.replace(current, current["version"])
        self.jobs.reserve(job_a, "call-a", "search", "deepseek_anthropic")
        reconciling = self.jobs.cancel(job_a)
        self.assertEqual(reconciling["status"], "RECONCILING")
        with self.assertRaises(SearchLeaseBusy):
            self.jobs.admit(self._job(job_b, datetime.now(timezone.utc)))

        self.jobs.finish_call(job_a, "call-a", "CANCELLED")
        current = self.jobs.get(job_a)
        current.update(status="CANCELLED")
        self.jobs.replace(current, current["version"])
        self.jobs.admit(self._job(job_b, datetime.now(timezone.utc)))
        current_b = self.jobs.get(job_b)
        current_b.update(status="RUNNING")
        self.jobs.replace(current_b, current_b["version"])

        # This represents an old MCP process whose stdio/HTTP request arrives only after B starts.
        # Its immutable process binding stays A; reserve(A) is rejected before provider dispatch.
        with patch.dict(os.environ, {"DATABASE_URL": DSN, "ZHIJUAN_SKIP_DOTENV": "1",
                                     "ZHIJUAN_TEMPLATE_SEARCH_JOB_ID": job_a}):
            stale_process = TemplateSearchTools()
            with self.assertRaises(ValueError):
                stale_process.call("web_search", {"query": "late old call"})
        self.assertEqual(self.jobs.counts(job_b), {"searches": 0, "reads": 0})
        self.jobs.reserve(job_b, "call-b", "search", "deepseek_anthropic")
        self.assertEqual(self.jobs.counts(job_b), {"searches": 1, "reads": 0})


if __name__ == "__main__":
    unittest.main()
