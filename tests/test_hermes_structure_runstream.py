"""The real Hermes HTTP adapter subscribes structure-parser activity with no tool grant."""
import json
import time
import unittest

import httpx

from reference_code.adapter_contract import RunRequest
from services.hermes_adapter.http_adapter import HermesHttpAdapter
from services.workbench.structure_feedback import StructureFeedback


class StructureRunStreamTests(unittest.TestCase):
    def test_execute_stage_starts_stream_and_saves_only_delta_metadata(self):
        seen = []
        event = {"run_id": "run_stream123", "event": "message.delta", "delta": '{"sections":['}

        def handler(request):
            seen.append((request.method, request.url.path))
            if request.method == "POST":
                self.assertNotIn(b'"tools"', request.content)
                return httpx.Response(202, json={"run_id": "run_stream123", "status": "started"})
            if request.url.path.endswith("/events"):
                payload = b"data: " + json.dumps(event).encode() + b"\n\n"
                return httpx.Response(200, content=payload, headers={"content-type": "text/event-stream"})
            if request.url.path == "/v1/runs/run_stream123":
                if sum(path == request.url.path for _, path in seen) == 1:
                    time.sleep(0.02)
                    return httpx.Response(200, json={"run_id": "run_stream123", "status": "running"})
                return httpx.Response(200, json={"run_id": "run_stream123", "status": "completed",
                    "completed": True, "partial": False, "output": "{}"})
            raise AssertionError(f"unexpected fake HTTP route: {request.method} {request.url.path}")

        adapter = HermesHttpAdapter("http://hermes.fake", "fake-key",
            httpx.Client(transport=httpx.MockTransport(handler)), poll_interval=0.01)
        saved = []
        feedback = StructureFeedback({"job_id": "stream-test", "started_at": "2026-10-12T00:00:00+00:00"},
            lambda changes: saved.append(changes["feedback"]))
        request = RunRequest("workbench-structure-stream-test", "custom:totokens", "gpt-5.6-sol",
            "template_structure_parser", {"input": {"template_id": "template-test"}},
            "template_structure_v1", "", "", 1, "", "isolated-local-template-parser-no-tools")

        def emit(item):
            if item.get("event") == "hermes_run_admitted":
                feedback.admitted(item.get("run_id"))
            elif item.get("event") == "activity":
                feedback.activity(item)

        result = adapter.run_stage(request, emit_event=emit)
        adapter.client.close()
        feedback.stage("failed")
        self.assertEqual(result.status, "FAILED")
        self.assertIn(("GET", "/v1/runs/run_stream123/events"), seen)
        self.assertEqual(feedback.value["received_chars"], len(event["delta"]))
        self.assertEqual(saved[-1]["received_chars"], len(event["delta"]))
        self.assertNotIn("delta", json.dumps(saved, ensure_ascii=False))
        self.assertNotIn("sections", json.dumps(saved, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
