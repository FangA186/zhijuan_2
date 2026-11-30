import copy
import unittest
from unittest.mock import Mock, patch

from services.workbench.command_worker import run_workbench_message


class FakeJobRepository:
    def __init__(self, job): self.job = copy.deepcopy(job)
    def get_by_job_id(self, _job_id): return copy.deepcopy(self.job)
    def replace(self, job, expected):
        if self.job["version"] != expected: raise RuntimeError("CAS")
        self.job = copy.deepcopy(job)
        return copy.deepcopy(self.job)


class FakeWorkbenchRepository:
    def __init__(self, jobs): self.jobs = jobs; self.saved = None
    def get(self, _session_id):
        return {"session_id": "s1", "exam_id": "s1", "version": 3,
            "state": {}, "messages": [{"id": "m1", "role": "user", "text": "请生成试卷",
                "execution": {"status": "PENDING"}}], "files": []}
    def save_command_output(self, *args, **kwargs): self.saved = (args, kwargs)


def queued_job():
    return {"job_id": "j1", "job_kind": "workbench_message", "exam_id": "workbench:j1",
        "session_id": "s1", "message_id": "m1", "status": "QUEUED", "version": 1,
        "deadline_utc": "2099-01-01T00:00:00+00:00"}


class WorkbenchCommandDiagnosticTests(unittest.TestCase):
    def test_preparation_failure_persists_safe_phase_and_exception_code(self):
        repo = FakeJobRepository(queued_job())
        runtime = Mock()
        workbench = FakeWorkbenchRepository(repo)
        with patch("services.workbench.command_worker.WorkbenchRepository", return_value=workbench), \
                patch("services.workbench.command_worker._context", side_effect=OSError("PRIVATE_SQL_TEXT_SENTINEL")):
            run_workbench_message("j1", repository=repo, runtime=runtime)
        runtime.run.assert_not_called()
        self.assertEqual(repo.job["status"], "FAILED")
        self.assertEqual(repo.job["stage"], "preparation_failed")
        code = "WORKBENCH_COMMAND_PREPARATION_OSERROR"
        self.assertEqual(repo.job["diagnostic_code"], code)
        self.assertEqual(workbench.saved[1]["action"]["error_code"], code)
        self.assertNotIn("PRIVATE_SQL_TEXT_SENTINEL", str(repo.job))
        self.assertNotIn("PRIVATE_SQL_TEXT_SENTINEL", str(workbench.saved))

    def test_unknown_runtime_failure_keeps_reconciling_without_replay(self):
        repo = FakeJobRepository(queued_job())
        workbench = FakeWorkbenchRepository(repo)
        context = {"session_id": "s1", "exam_id": "s1", "spec_revision": None}

        class Runtime:
            calls = 0
            def run(self, job, _context, _text, emit, _cancelled):
                self.calls += 1
                emit({"event": "hermes_run_admitted", "run_id": "run_12345678"})
                raise TimeoutError("PRIVATE_REMOTE_DETAIL_SENTINEL")

        runtime = Runtime()
        with patch("services.workbench.command_worker.WorkbenchRepository", return_value=workbench), \
                patch("services.workbench.command_worker._context", return_value=context):
            run_workbench_message("j1", repository=repo, runtime=runtime)
        self.assertEqual(runtime.calls, 1)
        self.assertEqual(repo.job["status"], "RECONCILING")
        self.assertEqual(repo.job["stage"], "reconciling")
        code = "WORKBENCH_COMMAND_RUNTIME_TIMEOUTERROR"
        self.assertEqual(repo.job["diagnostic_code"], code)
        self.assertEqual(workbench.saved[1]["action"]["error_code"], code)
        self.assertIn(code, workbench.saved[0][3])
        self.assertNotIn("PRIVATE_REMOTE_DETAIL_SENTINEL", str(repo.job))
        self.assertNotIn("PRIVATE_REMOTE_DETAIL_SENTINEL", str(workbench.saved))


if __name__ == "__main__": unittest.main()
