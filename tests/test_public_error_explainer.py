import threading
import time
import unittest
from unittest.mock import patch

from services.public_errors.explainer import clear_cache_for_tests, explain
from services.public_errors.normalize import normalize_error


class FakeRunner:
    def __init__(self, result=None, tools=True, delay=0):
        self.result, self.tools, self.delay = result, tools, delay
        self.calls = 0
        self.request = None

    def capabilities(self):
        return {"tools_disabled": self.tools}

    def require_isolated(self, role):
        if role != "error_explainer":
            raise AssertionError(role)

    def run_stage(self, request, emit, cancelled):
        self.calls += 1
        self.request = request
        time.sleep(self.delay)
        return self.result


class ErrorExplainerTests(unittest.TestCase):
    def setUp(self):
        clear_cache_for_tests()

    @patch("services.api.settings.settings")
    def test_safe_payload_role_and_event_cache(self, settings):
        settings.deepseek_model_id = "test-model"
        runner = FakeRunner(type("Result", (), {"status": "SUCCEEDED", "payload": {
            "title": "检查填写内容", "message": "请核对格式后再试。"}})())
        error = normalize_error(code="BAD_INPUT", status=422, message="sensitive ignored")
        result = explain(error, runner=runner)
        again = explain(error, runner=runner)
        self.assertEqual(result.explanation_source, "ai")
        self.assertEqual(again.id, result.id)
        self.assertEqual(runner.calls, 1)
        self.assertEqual(runner.request.role, "error_explainer")
        self.assertNotIn("sensitive ignored", str(runner.request.input_payload))
        self.assertFalse(runner.request.material_paths)
        self.assertEqual(runner.request.max_iterations, 1)

    def test_unverified_tool_disable_falls_back_without_call(self):
        runner = FakeRunner(tools=False)
        error = normalize_error(code="DENIED", status=403)
        original = error.message
        self.assertEqual(explain(error, runner=runner).explanation_source, "fallback")
        self.assertEqual(error.message, original)
        self.assertEqual(runner.calls, 0)

    def test_dict_field_errors_are_safe_and_normalized(self):
        from services.public_errors.models import PublicError
        error = normalize_error(code="INVALID", status=422,
            fields=[{"field": "body.name", "code": "missing", "message": "Required"}])
        self.assertEqual(error.field_errors[0].field, "body.name")

    def test_bad_output_and_failed_run_fall_back(self):
        for result in [type("R", (), {"status": "SUCCEEDED", "payload": {"message": "only"}})(),
                       type("R", (), {"status": "FAILED", "payload": None})()]:
            clear_cache_for_tests()
            runner = FakeRunner(result)
            value = explain(normalize_error(code="E", status=500), runner=runner)
            self.assertEqual(value.explanation_source, "fallback")
            self.assertTrue(value.message)

    @patch("services.api.settings.settings")
    def test_concurrent_same_event_runs_once(self, settings):
        settings.deepseek_model_id = "test-model"
        runner = FakeRunner(type("R", (), {"status": "SUCCEEDED", "payload": {
            "title": "标题", "message": "说明"}})(), delay=0.05)
        error = normalize_error(code="E", status=500)
        outputs = []
        threads = [threading.Thread(target=lambda: outputs.append(explain(error, runner=runner))) for _ in range(5)]
        for thread in threads: thread.start()
        for thread in threads: thread.join()
        self.assertEqual(runner.calls, 1)
        self.assertEqual(len(outputs), 5)


if __name__ == "__main__":
    unittest.main()
