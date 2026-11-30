"""Trusted parser usage receipts are idempotent by task identity, not token totals."""
import unittest

from services.template_documents.reconciliation import _record_usage


class UsageReceiptDedupeTests(unittest.TestCase):
    def test_worker_record_and_repeat_reconcile_dedupe_same_task_only(self):
        first = {"source": "budget_proxy", "task_ref": "parser-run-a", "prompt_tokens": 7,
            "completion_tokens": 4, "total_tokens": 11}

        class Jobs:
            def __init__(self):
                self.job = {"job_id": "job", "version": 1, "usage_runs": [dict(first)]}

            def get(self, _job_id): return dict(self.job)

            def replace(self, job, expected):
                assert self.job["version"] == expected
                self.job = dict(job)
                return dict(self.job)

        jobs = Jobs()
        _record_usage(jobs, "job", first)
        _record_usage(jobs, "job", first)
        self.assertEqual(len(jobs.job["usage_runs"]), 1)
        _record_usage(jobs, "job", {**first, "task_ref": "parser-run-b"})
        self.assertEqual(len(jobs.job["usage_runs"]), 2)
        self.assertEqual({item["task_ref"] for item in jobs.job["usage_runs"]},
                         {"parser-run-a", "parser-run-b"})


if __name__ == "__main__":
    unittest.main()
