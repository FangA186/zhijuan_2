"""Known provider output length failures keep a precise native error code."""
import unittest

from services.hermes_adapter.run_stream import terminal_failure


class HermesOutputTruncationTests(unittest.TestCase):
    def test_truncated_provider_stream_is_failed_with_known_usage(self):
        result = terminal_failure({"error": "provider_output_truncated", "partial": False},
            {"prompt_tokens": 12, "completion_tokens": 4096, "total_tokens": 4108})
        self.assertEqual(result.status, "FAILED")
        self.assertEqual(result.error_code, "HERMES_OUTPUT_TRUNCATED")
        self.assertEqual(result.usage["completion_tokens"], 4096)

    def test_invalid_completed_json_is_not_reconciliation_unknown(self):
        result = terminal_failure({"error": "provider_stream_invalid_json", "partial": False},
            {"prompt_tokens": 12, "completion_tokens": 8, "total_tokens": 20})
        self.assertEqual(result.status, "FAILED")
        self.assertEqual(result.error_code, "HERMES_OUTPUT_INVALID")


if __name__ == "__main__":
    unittest.main()
