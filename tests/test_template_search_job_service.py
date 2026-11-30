import hashlib
import json
import unittest
from unittest.mock import MagicMock, patch

from services.template_search.job_service import SearchRequestConflict, TemplateSearchJobService


# Retained historical semantics only; current production admission is tested without overrides elsewhere.
@patch('services.template_search.policy.SEARCH_ENABLED', True)
class TemplateSearchIdempotencyTests(unittest.TestCase):
    def setUp(self):
        self.region = {"province_code": "310000", "city_code": "310100", "data_version": "region-v1"}
        self.curriculum = {"textbook_id": "book", "subject": "语文", "grade": "高一", "volume": "上册"}
        self.context = {"target_region": self.region, "curriculum": self.curriculum,
                        "purpose": "review", "prompt": "上海期中"}
        self.jobs = MagicMock()
        self.templates = MagicMock()
        self.service = TemplateSearchJobService(self.jobs, self.templates, runtime=MagicMock())

    def test_existing_request_is_recovered_before_runtime_readiness(self):
        self.service.public = MagicMock(return_value={"job_id": "existing"})
        request_hash = hashlib.sha256(json.dumps(self.context, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        self.jobs.find_by_request_key.return_value = {"job_id": "existing", "request_hash": request_hash}
        self.service._assert_ready = MagicMock(side_effect=AssertionError("must not probe a recovered request"))
        with patch("services.template_search.job_service.validate_region", return_value=self.region), \
                patch("services.template_search.job_service.validate_search_context", return_value=self.curriculum), \
                patch("services.template_search.job_service.validate_search_purpose", return_value="review"):
            result = self.service.start("retry-key-123", self.context)
        self.assertEqual(result, {"job_id": "existing"})
        self.jobs.admit.assert_not_called()
        self.service._assert_ready.assert_not_called()

    def test_public_job_projection_exposes_only_result_metadata(self):
        self.jobs.counts.return_value = {"searches": 2, "reads": 7}
        self.jobs.calls.return_value = []
        self.templates.search_candidates.return_value = []
        job = {"job_id": "finished", "status": "FAILED", "version": 3,
            "created_at": "now", "updated_at": "now", "provider": "deepseek_anthropic",
            "search_context": self.context, "activity": [], "error": "检索未完成",
            "error_code": "HERMES_OUTPUT_INVALID:JSONDecodeError:L1:C1", "hermes_status": "FAILED",
            "usage": {"hermes": {"input_tokens": 12, "output_tokens": 3}}, "usage_status": "reported"}
        public = self.service.public(job)
        self.assertEqual(public["error_code"], job["error_code"])
        self.assertEqual(public["hermes_status"], "FAILED")
        self.assertEqual(public["usage"], job["usage"])
        self.assertEqual(public["usage_status"], "reported")
        self.assertNotIn("payload", public)

    def test_same_key_with_different_request_is_rejected_before_readiness(self):
        self.jobs.find_by_request_key.return_value = {"job_id": "existing", "request_hash": "other"}
        self.service._assert_ready = MagicMock(side_effect=AssertionError("must not probe a conflict"))
        with patch("services.template_search.job_service.validate_region", return_value=self.region), \
                patch("services.template_search.job_service.validate_search_context", return_value=self.curriculum), \
                patch("services.template_search.job_service.validate_search_purpose", return_value="review"), \
                self.assertRaises(SearchRequestConflict):
            self.service.start("retry-key-123", self.context)
        self.jobs.admit.assert_not_called()
        self.service._assert_ready.assert_not_called()


if __name__ == "__main__":
    unittest.main()
