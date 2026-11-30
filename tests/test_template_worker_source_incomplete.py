"""Incomplete source bundles fail before a parser call or budget admission."""
import copy
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from services.template_documents import worker


class Jobs:
    def __init__(self):
        self.job = {"job_id": "job-1", "job_kind": "template_parse", "template_id": "t1",
            "source_revision": "rev-1", "status": "QUEUED", "stage": "queued", "version": 1,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "usage_status": "unknown", "usage_runs": []}

    def get(self, _job_id):
        return copy.deepcopy(self.job)

    def replace(self, job, expected):
        if self.job["version"] != expected:
            raise RuntimeError("stale job")
        self.job = copy.deepcopy(job)
        return copy.deepcopy(job)


class Templates:
    def __init__(self, bundle):
        self.bundle = bundle

    def get_source_snapshot(self, _template_id):
        return {"file_refs": []}

    def get_source_bundle(self, _template_id):
        return self.bundle


class Parser:
    def require_isolated_profile(self):
        return None

    def parse_chunk(self, *_args):
        raise AssertionError("incomplete source must fail before model admission")


class FailedParserWithUsage(Parser):
    def parse_chunk(self, *_args):
        from reference_code.adapter_contract import RunResult
        return RunResult("FAILED", None, (), {"input_tokens": 9, "output_tokens": 4096,
            "total_tokens": 4105}, "HERMES_OUTPUT_TRUNCATED")


class TemplateWorkerSourceTests(unittest.TestCase):
    def test_incomplete_or_erroneous_bundle_never_calls_parser(self):
        cases = [
            {"complete": False, "errors": [], "segments": [{"source_id": "s1"}]},
            {"complete": True, "errors": [{"code": "PAGE_TEXT_MISSING"}],
             "segments": [{"source_id": "s1"}]},
        ]
        for bundle in cases:
            with self.subTest(bundle=bundle):
                jobs = Jobs()
                templates = Templates(bundle)
                with patch.object(worker, "ParseJobRepository", return_value=jobs), \
                     patch.object(worker, "TemplateDocumentRepository", return_value=templates):
                    worker.run_parse_job("job-1", runtime=Parser())
                self.assertEqual(jobs.job["status"], "FAILED")
                self.assertEqual(jobs.job["error_code"], "TEMPLATE_SOURCE_PREPROCESS_INCOMPLETE")
                self.assertIn("未调用模型", jobs.job["error"])

    def test_failed_known_usage_is_saved_with_terminal_job(self):
        jobs = Jobs()
        bundle = {"complete": True, "errors": [], "segments": [{"source_id": "s1",
            "asset_id": "a1", "page": 1, "paragraph_id": "p1", "text": "题干", "kind": "text"}],
            "assets": [{"asset_id": "a1", "filename": "paper.png", "media_type": "image/png"}]}
        with patch.object(worker, "ParseJobRepository", return_value=jobs), \
             patch.object(worker, "TemplateDocumentRepository", return_value=Templates(bundle)):
            worker.run_parse_job("job-1", runtime=FailedParserWithUsage())
        self.assertEqual(jobs.job["status"], "FAILED")
        self.assertEqual(jobs.job["usage_status"], "reported", jobs.job)
        self.assertEqual(jobs.job["usage_runs"][0]["output_tokens"], 4096)


if __name__ == "__main__":
    unittest.main()
